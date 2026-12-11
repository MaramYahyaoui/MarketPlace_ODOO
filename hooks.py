import csv
import json
import logging

from odoo import Command
from odoo.tools import file_open

_logger = logging.getLogger(__name__)
MOD = 'second_hand_marketplace'


def _ref(env, xmlid):
    """Résout un identifiant XML propre au module sans échouer s'il est absent."""
    return env.ref(f'{MOD}.{xmlid}', raise_if_not_found=False)


def _setup_currency_and_company(env):
    """Passe la société en TND (si aucune écriture comptable n'existe) et applique la marque."""
    tnd = env.ref('base.TND', raise_if_not_found=False)
    if not tnd:
        return
    tnd.active = True
    company = env.company
    try:
        with env.cr.savepoint():
            if company.currency_id != tnd and not env['account.move'].search_count([]):
                company.currency_id = tnd
                env['product.pricelist'].search([('currency_id', '!=', tnd.id)]).write({'currency_id': tnd.id})
    except Exception as e:  # pragma: no cover
        _logger.warning("Impossible de passer la société en TND automatiquement: %s", e)
    if company.name in ('My Company', 'YourCompany', 'My Company (San Francisco)'):
        company.name = 'Seconde Vie'
    try:
        import base64
        with file_open(f'{MOD}/static/src/img/logo.png', 'rb') as f:
            company.logo = base64.b64encode(f.read())
    except Exception as e:  # pragma: no cover
        _logger.warning("Logo non appliqué: %s", e)


def _load_stock(env):
    """Initialise les quantités de stock à partir du fichier CSV du module."""
    warehouse = env['stock.warehouse'].search([('company_id', '=', env.company.id)], limit=1)
    if not warehouse:
        return
    location = warehouse.lot_stock_id
    Quant = env['stock.quant'].with_context(inventory_mode=True)
    with file_open(f'{MOD}/data/source/stock.csv', 'r') as f:
        for row in csv.DictReader(f):
            qty = float(row['qty'])
            tmpl = _ref(env, row['product'])
            if not tmpl or qty <= 0:
                continue
            quant = Quant.create({
                'product_id': tmpl.product_variant_id.id,
                'location_id': location.id,
                'inventory_quantity': qty,
            })
            quant.action_apply_inventory()


def _load_orders(env):
    """Importe les commandes historiques décrites dans le fichier JSON du module."""
    with file_open(f'{MOD}/data/source/sale_orders.json', 'r') as f:
        orders = json.load(f)
    state_map = {'Sales Order': 'sale', 'Cancelled': 'cancel', 'Quotation': 'draft'}
    SO = env['sale.order'].with_context(tracking_disable=True, mail_create_nolog=True, mail_notrack=True)
    website = env['website'].search([], limit=1)
    for o in orders:
        partner = _ref(env, o['partner'])
        if not partner:
            continue
        lines = []
        for prod_xmlid, qty, price in o['lines']:
            tmpl = _ref(env, prod_xmlid)
            if tmpl:
                lines.append(Command.create({
                    'product_id': tmpl.product_variant_id.id,
                    'product_uom_qty': qty,
                    'price_unit': price,
                }))
        if not lines:
            continue
        vals = {
            'partner_id': partner.id,
            'date_order': o['date'],
            'order_line': lines,
            'state': state_map.get(o['status'], 'draft'),
        }
        if website:
            vals['website_id'] = website.id
        SO.create(vals)


def _release_imported_reservations(env):
    """Les commandes importées sont de l'historique : on annule leurs livraisons en attente pour
    qu'elles ne réservent pas le stock (sinon le site affiche « Rupture de stock » partout)."""
    try:
        with env.cr.savepoint():
            pickings = env['stock.picking'].search([
                ('picking_type_code', '=', 'outgoing'), ('state', 'not in', ('done', 'cancel'))])
            pickings.action_cancel()
    except Exception as e:  # pragma: no cover
        _logger.warning("Livraisons importées non annulées: %s", e)


def _setup_website(env):
    """Configure le nom et les entrées de navigation des sites web existants."""
    websites = env['website'].search([])
    # Option comparaison de prix (prix neuf barré)
    group = env.ref('website_sale.group_product_price_comparison', raise_if_not_found=False)
    if group:
        env.ref('base.group_user').write({'implied_ids': [Command.link(group.id)]})
    for website in websites:
        if website.name in ('My Website', 'Website'):
            website.name = 'Seconde Vie'
        top = website.menu_id
        if not top:
            continue
        # Remplace les entrées de menu par défaut par celles de la marketplace
        old_urls = ('/', '/shop', '/contactus', '/aboutus', '/blog', '/event', '/slides', '/forum', '/helpdesk')
        top.child_id.filtered(lambda m: m.url in old_urls).unlink()
        wanted = [
            ('Accueil', '/'),
            ('Boutique', '/shop'),
            ('Comment ça marche', '/comment-ca-marche'),
            ('Vendre chez nous', '/devenir-fournisseur'),
            ('Contact', '/contactus'),
        ]
        existing = top.child_id.mapped('url')
        seq = 10
        for name, url in wanted:
            if url not in existing:
                env['website.menu'].create({
                    'name': name, 'url': url, 'parent_id': top.id,
                    'website_id': website.id, 'sequence': seq,
                })
            seq += 10


def post_init_hook(env):
    """Applique les réglages initiaux, importe les données et configure la boutique."""
    _setup_currency_and_company(env)
    _load_stock(env)
    _load_orders(env)
    _release_imported_reservations(env)
    env['product.template'].search([('supplier_id', '!=', False)])._marketplace_sync_ribbon()
    _setup_website(env)
