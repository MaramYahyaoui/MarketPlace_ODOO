from odoo import models


class StockMove(models.Model):
    """Recalcule le bandeau « Rupture de stock » quand un mouvement change d'état
    (confirmation, réservation, annulation d'une livraison, livraison faite)."""
    _inherit = 'stock.move'

    def write(self, vals):
        """Synchronise les bandeaux des articles concernés après un changement d'état."""
        res = super().write(vals)
        if 'state' in vals:
            templates = self.sudo().product_id.product_tmpl_id.filtered('supplier_id')
            if templates:
                templates._marketplace_sync_ribbon()
        return res
