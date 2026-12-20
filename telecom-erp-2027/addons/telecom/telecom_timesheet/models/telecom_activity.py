from odoo import fields, models


class TelecomActivity(models.Model):
    _inherit = 'telecom.activity'

    timesheet_requires_task = fields.Boolean(
        string='Intervention obligatoire au pointage',
        help='Une ligne de temps de ce type d’activité doit indiquer l’intervention (et donc le site).')
