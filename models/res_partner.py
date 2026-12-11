from odoo import api, fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    is_marketplace_supplier = fields.Boolean(string='Fournisseur marketplace', index=True)
    supplier_commission = fields.Float(
        string='Commission marketplace (%)', default=10.0,
        help="Pourcentage retenu par la marketplace sur les ventes de ce fournisseur.")
    supplier_product_ids = fields.One2many('product.template', 'supplier_id', string='Annonces')
    supplier_product_count = fields.Integer(compute='_compute_supplier_product_count')

    @api.depends('supplier_product_ids')
    def _compute_supplier_product_count(self):
        """Calcule le nombre d'annonces de chaque fournisseur, y compris les archivées."""
        data = self.env['product.template'].with_context(active_test=False)._read_group(
            [('supplier_id', 'in', self.ids)], ['supplier_id'], ['__count'])
        counts = {partner.id: count for partner, count in data}
        for partner in self:
            partner.supplier_product_count = counts.get(partner.id, 0)

    def action_view_supplier_products(self):
        """Ouvre la liste des annonces associées au fournisseur courant."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Annonces',
            'res_model': 'product.template',
            'view_mode': 'list,form',
            'domain': [('supplier_id', '=', self.id)],
            'context': {'default_supplier_id': self.id},
        }
