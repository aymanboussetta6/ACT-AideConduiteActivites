from odoo import fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    telecom_is_subcontractor = fields.Boolean(
        string='Sous-traitant', index=True,
        help='Entreprise sous-traitante : ses commandes d’achat sont proposées en nature « sous-traitance ».')
