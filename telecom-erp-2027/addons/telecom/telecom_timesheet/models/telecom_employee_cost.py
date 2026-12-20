from odoo import api, fields, models
from odoo.exceptions import ValidationError


class TelecomEmployeeCost(models.Model):
    """Coût horaire chargé d'un employé sur une période : la base du coût de main-d'œuvre des affaires.

    Le coût est figé sur chaque ligne de temps à sa saisie (RG-17) : modifier ou ajouter une période ne revalorise
    pas les heures déjà pointées.
    """
    _name = 'telecom.employee.cost'
    _inherit = ['telecom.audit.mixin']
    _description = 'Coût horaire chargé'
    _order = 'employee_id, date_start desc'

    _telecom_audit_fields = ('employee_id', 'hourly_cost', 'date_start', 'date_end')

    employee_id = fields.Many2one('hr.employee', string='Employé', required=True, index=True, ondelete='restrict')
    company_id = fields.Many2one(related='employee_id.company_id', store=True, string='Société')
    currency_id = fields.Many2one(related='company_id.currency_id', string='Devise')
    hourly_cost = fields.Monetary(string='Coût horaire chargé', required=True)
    date_start = fields.Date(string='Du', required=True)
    date_end = fields.Date(string='Au', help='Vide : en vigueur jusqu’à nouvel ordre.')
    note = fields.Char(string='Commentaire')

    @api.depends('employee_id', 'date_start')
    def _compute_display_name(self):
        for cost in self:
            cost.display_name = f'{cost.employee_id.name} – {cost.date_start or ""}'

    @api.constrains('employee_id', 'hourly_cost', 'date_start', 'date_end')
    def _check_period(self):
        for cost in self:
            if cost.hourly_cost <= 0:
                raise ValidationError(self.env._('Le coût horaire doit être positif.'))
            if cost.date_end and cost.date_end < cost.date_start:
                raise ValidationError(self.env._('La fin de période précède son début.'))
            domain = [('id', '!=', cost.id), ('employee_id', '=', cost.employee_id.id),
                      '|', ('date_end', '=', False), ('date_end', '>=', cost.date_start)]
            if cost.date_end:
                domain.append(('date_start', '<=', cost.date_end))
            overlap = self.sudo().search(domain, limit=1)
            if overlap:
                raise ValidationError(self.env._(
                    '%(employee)s : cette période chevauche celle du %(start)s.',
                    employee=cost.employee_id.name, start=overlap.date_start))

    @api.model
    def _find(self, employee, date):
        return self.sudo().search([
            ('employee_id', '=', employee.id), ('date_start', '<=', date),
            '|', ('date_end', '=', False), ('date_end', '>=', date),
        ], limit=1)
