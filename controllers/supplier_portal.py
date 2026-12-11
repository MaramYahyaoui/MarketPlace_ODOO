import base64
import logging

from odoo import Command, http
from odoo.http import request
from odoo.addons.portal.controllers.portal import CustomerPortal

from ..models.product_template import OUT_OF_STOCK_HTML

_logger = logging.getLogger(__name__)
SUPPLIER_GROUP = 'second_hand_marketplace.group_marketplace_supplier'
CONDITIONS = [('like_new', 'Comme neuf'), ('very_good', 'Très bon état'), ('good', 'Bon état'), ('fair', 'État correct')]
MAX_IMAGE = 5 * 1024 * 1024


class SupplierPortal(CustomerPortal):

    # -------------------------------------------------------------- helpers
    def _get_supplier(self):
        """Retourne le partenaire fournisseur du compte courant, s'il est autorisé."""
        user = request.env.user
        if user._is_public() or not user.has_group(SUPPLIER_GROUP):
            return None
        return user.partner_id.commercial_partner_id

    def _product_owned(self, product_id, partner):
        """Retourne le produit demandé uniquement s'il appartient au fournisseur."""
        product = request.env['product.template'].sudo().with_context(active_test=False).browse(int(product_id)).exists()
        if not product or product.supplier_id != partner:
            return None
        return product

    def _set_stock(self, template, qty):
        """Applique une quantité d'inventaire au produit dans l'entrepôt de sa société."""
        env = request.env(su=True)
        variant = template.product_variant_id
        warehouse = env['stock.warehouse'].search([('company_id', '=', (template.company_id or env.company).id)], limit=1)
        if not variant or not warehouse:
            return
        location = warehouse.lot_stock_id
        Quant = env['stock.quant'].with_context(inventory_mode=True)
        quant = Quant.search([('product_id', '=', variant.id), ('location_id', '=', location.id)], limit=1)
        if quant:
            quant.write({'inventory_quantity': qty})
        else:
            quant = Quant.create({'product_id': variant.id, 'location_id': location.id, 'inventory_quantity': qty})
        quant.action_apply_inventory()

    def _form_values(self, partner, product=None, form=None, error=None):
        """Prépare les données communes du formulaire de création et modification."""
        public_cats = request.env['product.public.category'].sudo().search([])
        leaf = public_cats.filtered(lambda c: not c.child_id)
        if form is None and product:
            form = {
                'name': product.name, 'public_categ_id': product.public_categ_ids[:1].id,
                'condition': product.condition, 'warranty_months': product.warranty_months,
                'list_price': product.list_price, 'compare_list_price': product.compare_list_price,
                'description_sale': product.description_sale or '', 'qty': int(product.qty_available),
            }
        return {
            'partner': partner, 'product': product, 'form': form or {'condition': 'good', 'warranty_months': 1, 'qty': 1},
            'categories': leaf, 'conditions': CONDITIONS, 'error': error, 'page_name': 'supplier_products',
        }

    # -------------------------------------------------------------- routes
    @http.route(['/my', '/my/home'], type='http', auth='user', website=True)
    def home(self, **kw):
        """Redirige les fournisseurs vers leur tableau de bord dédié."""
        if self._get_supplier():
            return request.redirect('/my/supplier')
        return super().home(**kw)

    @http.route('/my/supplier', type='http', auth='user', website=True)
    def supplier_dashboard(self, **kw):
        """Affiche les statistiques, ventes et annonces récentes du fournisseur."""
        partner = self._get_supplier()
        if not partner:
            return request.redirect('/my')
        Product = request.env['product.template'].sudo()
        counts = {state: 0 for state in ('pending', 'approved', 'refused', 'draft')}
        for state, count in Product._read_group([('supplier_id', '=', partner.id)], ['marketplace_state'], ['__count']):
            counts[state] = count
        lines = request.env['sale.order.line'].sudo().search([('supplier_id', '=', partner.id), ('state', '=', 'sale')], order='create_date desc, id desc')
        currency = request.env.company.currency_id
        values = {
            'partner': partner, 'counts': counts, 'page_name': 'supplier_dashboard',
            'revenue': sum(lines.mapped('price_subtotal')),
            'commission': sum(lines.mapped('marketplace_commission')),
            'net': sum(lines.mapped('supplier_net')),
            'orders_count': len(lines.mapped('order_id')),
            'recent_lines': lines[:6], 'currency': currency,
            'pending_products': Product.search([('supplier_id', '=', partner.id), ('marketplace_state', '=', 'refused')], limit=5),
        }
        return request.render('second_hand_marketplace.supplier_dashboard', values)

    @http.route('/my/supplier/products', type='http', auth='user', website=True)
    def supplier_products(self, state=None, **kw):
        """Affiche les annonces du fournisseur, éventuellement filtrées par statut."""
        partner = self._get_supplier()
        if not partner:
            return request.redirect('/my')
        domain = [('supplier_id', '=', partner.id)]
        if state in ('pending', 'approved', 'refused', 'draft'):
            domain.append(('marketplace_state', '=', state))
        products = request.env['product.template'].sudo().search(domain, order='id desc')
        return request.render('second_hand_marketplace.supplier_products', {
            'partner': partner, 'products': products, 'state': state, 'page_name': 'supplier_products',
        })

    @http.route('/my/supplier/products/new', type='http', auth='user', website=True)
    def supplier_product_new(self, **kw):
        """Affiche le formulaire vierge de création d'une annonce fournisseur."""
        partner = self._get_supplier()
        if not partner:
            return request.redirect('/my')
        return request.render('second_hand_marketplace.supplier_product_form', self._form_values(partner))

    @http.route('/my/supplier/products/<int:product_id>/edit', type='http', auth='user', website=True)
    def supplier_product_edit(self, product_id, **kw):
        """Affiche le formulaire d'édition d'un produit appartenant au fournisseur."""
        partner = self._get_supplier()
        if not partner:
            return request.redirect('/my')
        product = self._product_owned(product_id, partner)
        if not product:
            return request.redirect('/my/supplier/products')
        return request.render('second_hand_marketplace.supplier_product_form', self._form_values(partner, product))

    @http.route('/my/supplier/products/save', type='http', auth='user', website=True, methods=['POST'])
    def supplier_product_save(self, product_id=None, name='', public_categ_id=None, condition='good',
                              warranty_months='0', list_price='0', compare_list_price='0',
                              description_sale='', qty='0', image=None, **kw):
        """Valide et enregistre une annonce, son image et son niveau de stock."""
        partner = self._get_supplier()
        if not partner:
            return request.redirect('/my')
        product = self._product_owned(product_id, partner) if product_id else None
        form = {
            'name': (name or '').strip(), 'public_categ_id': int(public_categ_id or 0), 'condition': condition,
            'warranty_months': warranty_months, 'list_price': list_price, 'compare_list_price': compare_list_price,
            'description_sale': description_sale, 'qty': qty,
        }
        try:
            price = float(str(list_price).replace(',', '.') or 0)
            compare = float(str(compare_list_price).replace(',', '.') or 0)
            quantity = max(int(float(qty or 0)), 0)
            warranty = max(int(float(warranty_months or 0)), 0)
        except ValueError:
            return request.render('second_hand_marketplace.supplier_product_form',
                                  self._form_values(partner, product, form, "Prix, quantité et garantie doivent être des nombres."))
        if not form['name'] or price <= 0 or condition not in dict(CONDITIONS):
            return request.render('second_hand_marketplace.supplier_product_form',
                                  self._form_values(partner, product, form, "Le nom, l'état et un prix supérieur à 0 sont obligatoires."))
        vals = {
            'name': form['name'], 'list_price': price, 'compare_list_price': compare if compare > price else 0.0,
            'condition': condition, 'warranty_months': warranty, 'description_sale': description_sale,
            'marketplace_state': 'pending', 'is_published': False, 'refusal_reason': False,
        }
        public = request.env['product.public.category'].sudo().browse(form['public_categ_id']).exists()
        if public:
            vals['public_categ_ids'] = [Command.set([public.id])]
            categ = request.env['product.category'].sudo().search([('name', '=', public.name)], limit=1)
            if categ:
                vals['categ_id'] = categ.id
        if image is not None and getattr(image, 'filename', ''):
            data = image.read()
            if len(data) > MAX_IMAGE:
                return request.render('second_hand_marketplace.supplier_product_form',
                                      self._form_values(partner, product, form, "La photo dépasse 5 Mo."))
            if data:
                vals['image_1920'] = base64.b64encode(data)
        Product = request.env['product.template'].sudo()
        if product:
            product.write(vals)
        else:
            vals.update({
                'type': 'consu', 'is_storable': True, 'sale_ok': True, 'supplier_id': partner.id,
                'allow_out_of_stock_order': False, 'show_availability': False,
                'out_of_stock_message': OUT_OF_STOCK_HTML,
            })
            product = Product.create(vals)
        self._set_stock(product, quantity)
        return request.redirect('/my/supplier/products?saved=1')

    @http.route('/my/supplier/products/<int:product_id>/archive', type='http', auth='user', website=True, methods=['POST'])
    def supplier_product_archive(self, product_id, **kw):
        """Archive une annonce appartenant au fournisseur courant."""
        partner = self._get_supplier()
        if not partner:
            return request.redirect('/my')
        product = self._product_owned(product_id, partner)
        if product:
            product.write({'active': False, 'is_published': False})
        return request.redirect('/my/supplier/products')

    @http.route('/my/supplier/orders', type='http', auth='user', website=True)
    def supplier_orders(self, **kw):
        """Affiche les lignes de commande et revenus associés au fournisseur."""
        partner = self._get_supplier()
        if not partner:
            return request.redirect('/my')
        lines = request.env['sale.order.line'].sudo().search(
            [('supplier_id', '=', partner.id), ('state', 'in', ('sale', 'cancel'))], order='create_date desc, id desc', limit=200)
        return request.render('second_hand_marketplace.supplier_orders', {
            'partner': partner, 'lines': lines, 'page_name': 'supplier_orders',
            'currency': request.env.company.currency_id,
            'total_net': sum(l.supplier_net for l in lines if l.state == 'sale'),
        })
