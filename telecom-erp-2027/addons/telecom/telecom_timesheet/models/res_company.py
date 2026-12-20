from odoo import fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    telecom_weekly_hours = fields.Float(
        string='Durée hebdomadaire de référence (h)', default=35.0,
        help='Au-delà, les heures pointées dans la semaine sont identifiées comme heures supplémentaires '
             '(durée légale par défaut ; à adapter aux accords de l’entreprise).')
