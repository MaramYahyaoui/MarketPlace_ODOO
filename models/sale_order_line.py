from odoo import api, fields, models


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    supplier_id = fields.Many2one(
        'res.partner', string='Fournisseur', compute='_compute_supplier_id',
        store=True, index=True)
    marketplace_commission = fields.Monetary(
        string='Commission marketplace', compute='_compute_marketplace_commission',
        store=True, currency_field='currency_id')
    supplier_net = fields.Monetary(
        string='Net fournisseur', compute='_compute_marketplace_commission',
        store=True, currency_field='currency_id')

    @api.depends('product_id.product_tmpl_id.supplier_id')
    def _compute_supplier_id(self):
        """Récupère le fournisseur de l'article vendu sur chaque ligne."""
        for line in self:
            line.supplier_id = line.product_id.product_tmpl_id.supplier_id

    @api.depends('price_subtotal', 'supplier_id.supplier_commission')
    def _compute_marketplace_commission(self):
        """Calcule la commission de la marketplace et le montant net fournisseur."""
        for line in self:
            rate = line.supplier_id.supplier_commission or 0.0
            line.marketplace_commission = line.price_subtotal * rate / 100.0 if line.supplier_id else 0.0
            line.supplier_net = line.price_subtotal - line.marketplace_commission if line.supplier_id else 0.0
