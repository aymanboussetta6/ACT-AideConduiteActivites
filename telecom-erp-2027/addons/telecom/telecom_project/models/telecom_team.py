from odoo import api, fields, models
from odoo.exceptions import ValidationError


class TelecomTeam(models.Model):
    """Équipe d'intervention d'une agence (salariés, intérimaires, sous-traitants)."""
    _name = 'telecom.team'
    _inherit = ['telecom.audit.mixin', 'telecom.agency.mixin']
    _description = "Équipe d'intervention"
    _order = 'name'

    _telecom_audit_fields = ('name', 'agency_id', 'leader_id', 'member_ids', 'active')

    name = fields.Char(string='Nom', required=True)
    agency_id = fields.Many2one(required=True)
    leader_id = fields.Many2one('hr.employee', string="Chef d'équipe", index=True)
    member_ids = fields.Many2many('hr.employee', 'telecom_team_hr_employee_rel', 'team_id', 'employee_id',
                                  string='Membres')
    active = fields.Boolean(string='Active', default=True)
    note = fields.Text(string='Notes')

    @api.constrains('leader_id', 'member_ids')
    def _check_leader(self):
        for team in self:
            if team.leader_id and team.leader_id not in team.member_ids:
                raise ValidationError(self.env._(
                    "%(team)s : le chef d'équipe doit faire partie des membres.", team=team.name))
