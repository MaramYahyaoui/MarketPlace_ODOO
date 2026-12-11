from odoo import fields, models


class MarketplaceChatLog(models.Model):
    _name = 'marketplace.chat.log'
    _description = 'Conversation chatbot'
    _order = 'create_date desc, id desc'

    session = fields.Char(index=True)
    partner_id = fields.Many2one('res.partner', string='Client')
    message = fields.Text(string='Message client')
    reply = fields.Text(string='Réponse du bot')
    lang = fields.Selection([('fr', 'Français'), ('ar', 'Arabe'), ('dz', 'Darija')], string='Langue')
    intent = fields.Char(string='Intention détectée', index=True)
    lead_id = fields.Many2one('crm.lead', string='Lead créé')
