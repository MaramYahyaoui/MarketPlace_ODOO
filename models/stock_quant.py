from odoo import api, models


class StockQuant(models.Model):
    """Met à jour le bandeau « Rupture de stock » du site dès que le stock d'un article change
    (réception, vente, inventaire, réservation)."""
    _inherit = 'stock.quant'

    def _sv_sync_ribbons(self):
        """Synchronise le bandeau des articles fournisseur liés à ces quantités."""
        templates = self.sudo().product_id.product_tmpl_id.filtered('supplier_id')
        if templates:
            templates._marketplace_sync_ribbon()

    @api.model_create_multi
    def create(self, vals_list):
        """Crée les quantités puis actualise les bandeaux des produits concernés."""
        quants = super().create(vals_list)
        quants._sv_sync_ribbons()
        return quants

    def write(self, vals):
        """Actualise les bandeaux si les quantités disponibles ou réservées changent."""
        res = super().write(vals)
        if 'quantity' in vals or 'reserved_quantity' in vals:
            self._sv_sync_ribbons()
        return res
