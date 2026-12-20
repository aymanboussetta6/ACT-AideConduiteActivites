from odoo import api, fields, models
from odoo.exceptions import UserError

TECHNICIAN_ROLES = [
    ('lead', "Chef d'équipe"),
    ('member', 'Équipier'),
]


class TelecomProductionTechnician(models.Model):
    """Technicien ayant réalisé la production (salarié, intérimaire ou sous-traitant)."""
    _name = 'telecom.production.technician'
    _inherit = ['telecom.audit.mixin']
    _description = 'Technicien de la production'
    _order = 'production_id, id'

    _telecom_audit_fields = ('employee_id', 'role', 'hours')

    production_id = fields.Many2one('telecom.production', string='Déclaration', required=True, index=True,
                                    ondelete='cascade')
    agency_id = fields.Many2one(related='production_id.agency_id', store=True, index=True, string='Agence')
    employee_id = fields.Many2one('hr.employee', string='Technicien', required=True, index=True, ondelete='restrict')
    staff_category = fields.Selection(related='employee_id.telecom_staff_category', string='Catégorie')
    role = fields.Selection(TECHNICIAN_ROLES, string='Rôle', default='member', required=True)
    hours = fields.Float(string='Heures', help='Temps passé sur cette production (indicatif ; le pointage fait foi).')

    _employee_unique = models.Constraint(
        'UNIQUE(production_id, employee_id)', 'Ce technicien figure déjà sur la déclaration.')

    def _check_editable(self, productions):
        frozen = productions.filtered(lambda p: p.state not in ('draft', 'to_correct'))
        if frozen:
            raise UserError(self.env._(
                '%(prod)s : les techniciens se modifient en brouillon ou en correction.',
                prod=frozen[0].display_name))

    @api.model_create_multi
    def create(self, vals_list):
        self._check_editable(self.env['telecom.production'].browse(
            [vals['production_id'] for vals in vals_list if vals.get('production_id')]))
        return super().create(vals_list)

    def write(self, vals):
        self._check_editable(self.production_id)
        return super().write(vals)

    def unlink(self):
        self._check_editable(self.production_id)
        return super().unlink()
