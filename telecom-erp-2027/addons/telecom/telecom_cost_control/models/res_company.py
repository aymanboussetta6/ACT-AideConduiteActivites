from odoo import fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    telecom_billing_delay_days = fields.Integer(
        string='Délai de facturation (jours)', default=30,
        help='Alerte « retard de facturation » : production acceptée non facturée depuis plus de ce délai.')
    telecom_max_weekly_hours = fields.Float(
        string='Heures hebdomadaires maximales', default=48.0,
        help='Alerte « pointages excessifs » : semaine d’un employé au-delà de ce total (48 h : durée maximale '
             'légale ; à ajuster selon les accords).')
