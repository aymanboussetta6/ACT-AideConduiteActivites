from odoo import api, fields, models
from odoo.exceptions import ValidationError


class ResUsers(models.Model):
    _inherit = 'res.users'

    telecom_agency_ids = fields.Many2many(
        'telecom.agency', 'telecom_agency_res_users_rel', 'user_id', 'agency_id',
        string='Agences autorisées',
        help="L'utilisateur voit les données de ces agences, et de toutes les agences rattachées "
             "aux directions de la liste. La direction générale voit tout.",
    )
    telecom_agency_id = fields.Many2one(
        'telecom.agency', string='Agence par défaut', domain="[('kind', '=', 'agency')]",
        help='Agence proposée par défaut sur les nouveaux documents.',
    )

    @api.constrains('telecom_agency_id', 'telecom_agency_ids')
    def _check_telecom_default_agency(self):
        for user in self:
            agency = user.telecom_agency_id
            if not agency:
                continue
            if agency.kind != 'agency':
                raise ValidationError(self.env._("L'agence par défaut doit être une agence, pas une direction."))
            if agency not in user.telecom_agency_ids._get_operational_agencies():
                raise ValidationError(self.env._(
                    "%(user)s : l'agence par défaut %(agency)s doit faire partie des agences autorisées.",
                    user=user.name, agency=agency.display_name))

    def write(self, vals):
        result = super().write(vals)
        if 'telecom_agency_ids' in vals:
            self.env['telecom.agency']._invalidate_access_rules()
        return result
