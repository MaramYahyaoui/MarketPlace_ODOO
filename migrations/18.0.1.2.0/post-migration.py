from odoo import SUPERUSER_ID, api

MESSAGE = '<p><strong class="text-danger">Rupture de stock</strong></p>'


def migrate(cr, version):
    """Mise à jour d'une base existante : plus aucune vente en rupture de stock + bandeaux « Rupture »."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    products = env['product.template'].with_context(active_test=False).search([('is_storable', '=', True)])
    products.write({
        'allow_out_of_stock_order': False,
        'show_availability': False,
        'out_of_stock_message': MESSAGE,
    })
    products.filtered('supplier_id')._marketplace_sync_ribbon()
