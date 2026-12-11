from odoo import http  # noqa: F401
from odoo.http import request

from odoo.addons.website_sale.controllers.main import WebsiteSale


class MarketplaceShopStock(WebsiteSale):
    """Aucune commande ni aucun paiement pour un article en rupture de stock.

    _check_cart() est appelé par /shop/checkout, /shop/confirm_order et /shop/payment.
    Les lignes en rupture sont retirées du panier (ou ramenées au stock disponible),
    puis le client est renvoyé au panier avec un message. En dernier recours, Odoo
    (website_sale_stock) refuse aussi la transaction de paiement elle-même.
    """

    def _check_cart(self, order_sudo):
        """Retire ou réduit les lignes du panier qui dépassent le stock disponible."""
        redirection = super()._check_cart(order_sudo)
        if redirection or not order_sudo:
            return redirection
        removed, reduced = [], []
        for line in order_sudo.order_line:
            product = line.product_id
            if not product.is_storable or product.allow_out_of_stock_order:
                continue
            _cart_qty, free_qty = order_sudo._get_cart_and_free_qty(product, line=line)
            if free_qty <= 0:
                removed.append(product.display_name)
                line.unlink()
            elif line.product_uom_qty > free_qty:
                reduced.append('%s (%d)' % (product.display_name, int(free_qty)))
                line.product_uom_qty = free_qty
        if not (removed or reduced):
            return None
        parts = []
        if removed:
            parts.append("Rupture de stock, article retiré de votre panier : %s." % ', '.join(removed))
        if reduced:
            parts.append("Stock limité, quantité ajustée : %s." % ', '.join(reduced))
        order_sudo.shop_warning = ' '.join(parts)
        return request.redirect('/shop/cart')
