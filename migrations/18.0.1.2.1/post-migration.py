from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Recale les bandeaux « Rupture de stock » sur le stock réel."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    env['product.template']._cron_sync_stock_ribbons()
