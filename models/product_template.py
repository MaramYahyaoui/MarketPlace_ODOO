from odoo import api, fields, models
from odoo.exceptions import UserError

CONDITIONS = [
    ('like_new', 'Comme neuf'),
    ('very_good', 'Très bon état'),
    ('good', 'Bon état'),
    ('fair', 'État correct'),
]
RIBBON_STYLE = {
    'like_new': ('#14564A', '#FFFFFF'),
    'very_good': ('#1F46B8', '#FFFFFF'),
    'good': ('#FFC83D', '#101A33'),
    'fair': ('#E4572E', '#FFFFFF'),
    'out_of_stock': ('#B3261E', '#FFFFFF'),
}
OUT_KEY = 'out_of_stock'               # clé spéciale : bandeau « Rupture de stock » (max 20 caractères)
OUT_LABEL = 'Rupture de stock'
LOW_STOCK = 3                          # à partir de ce stock (inclus), on affiche « Plus que N »
OUT_OF_STOCK_HTML = '<p><strong class="text-danger">Rupture de stock</strong></p>'


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    supplier_id = fields.Many2one(
        'res.partner', string='Fournisseur', index=True,
        domain=[('is_marketplace_supplier', '=', True)], tracking=True)
    condition = fields.Selection(CONDITIONS, string='État', default='good', tracking=True)
    warranty_months = fields.Integer(string='Garantie (mois)', default=1)
    marketplace_state = fields.Selection([
        ('draft', 'Brouillon'),
        ('pending', 'En attente de validation'),
        ('approved', 'Approuvée'),
        ('refused', 'Refusée'),
    ], string='Statut annonce', default='approved', tracking=True, index=True)
    refusal_reason = fields.Text(string='Motif du refus')
    savings_percent = fields.Integer(string='Économie (%)', compute='_compute_savings_percent')

    # ---- stock : jamais de vente en rupture (le paiement et la commande sont bloqués par website_sale_stock)
    allow_out_of_stock_order = fields.Boolean(default=False)
    show_availability = fields.Boolean(default=False)
    out_of_stock_message = fields.Html(default=OUT_OF_STOCK_HTML)
    sv_stock_qty = fields.Integer(string='Stock disponible', compute='_compute_sv_stock')
    sv_stock_status = fields.Selection([
        ('in', 'En stock'), ('low', 'Stock limité'), ('out', 'Rupture de stock'),
    ], string='Disponibilité', compute='_compute_sv_stock')
    condition_label = fields.Char(string='Libellé état', compute='_compute_condition_label')

    @api.depends('list_price', 'compare_list_price')
    def _compute_savings_percent(self):
        """Calcule l'économie affichée à partir des prix actuel et initial."""
        for rec in self:
            if rec.compare_list_price and rec.compare_list_price > rec.list_price:
                rec.savings_percent = round((1 - rec.list_price / rec.compare_list_price) * 100)
            else:
                rec.savings_percent = 0

    @api.depends('is_storable', 'product_variant_ids.free_qty')
    def _compute_sv_stock(self):
        """Stock réellement vendable : quantité libre (en stock moins les réservations),
        calculée comme le fait la boutique Odoo (entrepôt du site web)."""
        website = self.env['website'].sudo().get_current_website()
        for rec in self:
            s = rec.sudo()                      # le visiteur du site n'a pas accès aux quants
            if not s.is_storable:
                rec.sv_stock_qty, rec.sv_stock_status = 0, 'in'
                continue
            qty = int(sum(max(website._get_product_available_qty(v), 0) for v in s.product_variant_ids))
            rec.sv_stock_qty = qty
            rec.sv_stock_status = 'out' if qty <= 0 else ('low' if qty <= LOW_STOCK else 'in')

    @api.depends('condition')
    def _compute_condition_label(self):
        """Associe à chaque état produit son libellé destiné à l'affichage."""
        labels = dict(CONDITIONS)
        for rec in self:
            rec.condition_label = labels.get(rec.condition, '')

    # ------------------------------------------------------------------ workflow
    def action_submit(self):
        """Soumet l'annonce à validation et la retire de la publication."""
        self.write({'marketplace_state': 'pending', 'is_published': False})

    def action_approve(self):
        """Approuve et publie l'annonce en autorisant sa vente."""
        self.write({'marketplace_state': 'approved', 'is_published': True,
                    'sale_ok': True, 'refusal_reason': False})

    def action_refuse(self):
        """Refuse l'annonce et la retire de la publication."""
        self.write({'marketplace_state': 'refused', 'is_published': False})

    @api.model
    def _cron_sync_stock_ribbons(self):
        """Filet de sécurité : recale le bandeau « Rupture de stock » de toutes les annonces
        (Odoo libère certaines réservations sans passer par l'ORM, ex. annulation de livraisons)."""
        self.with_context(active_test=False).search([('supplier_id', '!=', False)])._marketplace_sync_ribbon()

    # ------------------------------------------------------------------ ribbons
    @api.model
    def _marketplace_ribbon_for(self, condition):
        """Return (or create) the website ribbon matching a condition. Introspects the
        ribbon model so it keeps working if field names differ between versions."""
        Ribbon = self.env['product.ribbon'].sudo()
        label = OUT_LABEL if condition == OUT_KEY else dict(CONDITIONS).get(condition)
        if not label:
            return Ribbon.browse()
        name_field = 'name' if 'name' in Ribbon._fields else 'html'
        ribbon = Ribbon.search([(name_field, '=', label)], limit=1)
        if not ribbon:
            bg, fg = RIBBON_STYLE[condition]
            vals = {name_field: label, 'bg_color': bg, 'text_color': fg}
            if 'position' in Ribbon._fields:
                vals['position'] = 'left'
            ribbon = Ribbon.create(vals)
        return ribbon

    def _marketplace_sync_ribbon(self):
        """Met à jour le bandeau produit selon son stock et son état."""
        if 'website_ribbon_id' not in self._fields or 'product.ribbon' not in self.env:
            return
        for rec in self:
            # rupture de stock -> bandeau rouge ; sinon bandeau de l'état de l'article
            key = OUT_KEY if rec.sv_stock_status == 'out' else rec.condition
            ribbon = self._marketplace_ribbon_for(key)
            if ribbon and rec.website_ribbon_id != ribbon:
                rec.sudo().website_ribbon_id = ribbon.id

    @api.model_create_multi
    def create(self, vals_list):
        """Crée les produits puis synchronise leurs bandeaux si l'état est renseigné."""
        records = super().create(vals_list)
        if any('condition' in v for v in vals_list):
            records._marketplace_sync_ribbon()
        return records

    def write(self, vals):
        """Synchronise les bandeaux après une modification de l'état ou du stockage."""
        res = super().write(vals)
        if 'condition' in vals or 'is_storable' in vals:
            self._marketplace_sync_ribbon()
        return res
