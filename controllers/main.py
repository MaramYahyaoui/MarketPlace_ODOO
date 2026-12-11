from odoo import http
from odoo.http import request
from odoo.addons.website.controllers.main import Website


def published_domain():
    """Construit le domaine des produits publiés, vendables et approuvés."""
    return [('is_published', '=', True), ('sale_ok', '=', True), ('marketplace_state', '=', 'approved')]


def homepage_values():
    """Prépare les produits, catégories et transporteurs affichés sur l'accueil."""
    Product = request.env['product.template'].sudo()
    domain = published_domain()
    latest = Product.search(domain, order='id desc', limit=60)
    in_stock = latest.filtered(lambda p: p.sv_stock_status != 'out')
    hero = (in_stock.filtered(lambda p: p.compare_list_price > p.list_price) or in_stock)[:3]
    new_arrivals = in_stock[:8] or latest[:8]
    categories = request.env['product.public.category'].sudo().search([('parent_id', '=', False)], order='sequence')
    cat_data = [{
        'cat': c,
        'count': Product.search_count(domain + [('public_categ_ids', 'child_of', c.id)]),
    } for c in categories]
    carriers = request.env['delivery.carrier'].sudo().search([('is_published', '=', True)], order='fixed_price, id')
    values = {
        'hero_products': hero,
        'new_arrivals': new_arrivals,
        'categories': [d for d in cat_data if d['count']],
        'carriers': carriers,
        'product_count': Product.search_count(domain),
        'supplier_count': request.env['res.partner'].sudo().search_count([('is_marketplace_supplier', '=', True)]),
    }
    return values


class MarketplaceWebsite(http.Controller):

    @http.route('/seconde-vie', type='http', auth='public', website=True, sitemap=True)
    def homepage(self, **kw):
        """Affiche la page d'accueil de la marketplace."""
        return request.render('second_hand_marketplace.homepage', homepage_values())

    @http.route('/comment-ca-marche', type='http', auth='public', website=True, sitemap=True)
    def how_it_works(self, **kw):
        """Affiche les informations sur le fonctionnement et la livraison."""
        carriers = request.env['delivery.carrier'].sudo().search([('is_published', '=', True)], order='fixed_price, id')
        return request.render('second_hand_marketplace.how_it_works', {'carriers': carriers})

    @http.route('/devenir-fournisseur', type='http', auth='public', website=True, sitemap=True)
    def supplier_apply(self, sent=None, **kw):
        """Affiche le formulaire public de candidature fournisseur."""
        return request.render('second_hand_marketplace.supplier_apply', {'sent': bool(sent)})

    @http.route('/devenir-fournisseur/envoyer', type='http', auth='public', website=True, methods=['POST'])
    def supplier_apply_submit(self, name='', company='', phone='', email='', city='', products='', message='', **kw):
        """Valide la candidature fournisseur et crée une piste CRM."""
        name = (name or '').strip()
        if not name or not (phone or email):
            return request.render('second_hand_marketplace.supplier_apply', {
                'error': "Indiquez votre nom et au moins un téléphone ou un email.",
                'sent': False, 'form': dict(name=name, company=company, phone=phone, email=email, city=city, products=products, message=message),
            })
        tag = request.env.ref('second_hand_marketplace.tag_supplier_application', raise_if_not_found=False)
        desc = "Produits proposés : %s\n\nMessage : %s" % (products or '-', message or '-')
        request.env['crm.lead'].sudo().create({
            'name': 'Candidature fournisseur - %s' % (company or name),
            'contact_name': name,
            'partner_name': company or False,
            'phone': phone or False,
            'email_from': email or False,
            'city': city or False,
            'description': desc,
            'type': 'lead',
            'tag_ids': [(6, 0, tag.ids)] if tag else False,
        })
        return request.redirect('/devenir-fournisseur?sent=1')


class MarketplaceHome(Website):
    """La page d'accueil du site ("/") affiche la page d'accueil Seconde Vie."""

    @http.route('/', type='http', auth='public', website=True, sitemap=True)
    def index(self, **kw):
        """Remplace la route racine du site par l'accueil de la marketplace."""
        return request.render('second_hand_marketplace.homepage', homepage_values())
