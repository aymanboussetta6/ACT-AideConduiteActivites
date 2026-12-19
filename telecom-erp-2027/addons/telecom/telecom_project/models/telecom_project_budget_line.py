from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

BUDGET_NATURES = [
    ('labor', 'Main-d’œuvre'),
    ('subcontracting', 'Sous-traitance'),
    ('purchases', 'Achats et matériel'),
    ('equipment', 'Engins et véhicules'),
    ('travel', 'Déplacements'),
    ('other', 'Autres coûts'),
]


class TelecomProjectBudgetLine(models.Model):
    """Budget de coûts d'une affaire, par nature.

    * tant que l'affaire est « à lancer », le budget initial se saisit librement (le budget révisé le suit) ;
    * au lancement, le budget initial est figé : seules les révisions (budget révisé) sont possibles,
      chacune historisée ; une ligne n'est plus supprimable (on la ramène à zéro) ;
    * une affaire clôturée ou annulée n'accepte plus aucune modification de budget.
    """
    _name = 'telecom.project.budget.line'
    _inherit = ['telecom.audit.mixin']
    _description = "Ligne de budget d'affaire"
    _order = 'project_id, sequence, id'

    _telecom_audit_fields = ('nature', 'name', 'initial_amount', 'current_amount')

    project_id = fields.Many2one('project.project', string='Affaire', required=True, index=True,
                                 ondelete='cascade', domain="[('telecom_affair_type', '!=', False)]")
    agency_id = fields.Many2one(related='project_id.agency_id', store=True, index=True, string='Agence')
    sequence = fields.Integer(default=10)
    nature = fields.Selection(BUDGET_NATURES, string='Nature', required=True)
    name = fields.Char(string='Libellé')
    currency_id = fields.Many2one(related='project_id.telecom_currency_id', string='Devise')
    initial_amount = fields.Monetary(string='Budget initial', currency_field='currency_id')
    current_amount = fields.Monetary(string='Budget révisé', currency_field='currency_id')
    note = fields.Char(string='Justification de la révision')

    @api.constrains('project_id')
    def _check_project(self):
        for line in self:
            if not line.project_id.telecom_affair_type:
                raise ValidationError(self.env._('Un budget ne peut être saisi que sur une affaire.'))

    def _check_project_state(self, projects, initial_changed=False, deleting=False):
        for project in projects:
            state = project.telecom_state
            if state in ('closed', 'cancelled'):
                raise UserError(self.env._(
                    '%(affair)s est clôturée ou annulée : son budget ne peut plus être modifié.',
                    affair=project.display_name))
            if state != 'draft' and (initial_changed or deleting):
                raise UserError(self.env._(
                    "%(affair)s est lancée : le budget initial est figé. Saisir la révision dans le budget révisé.",
                    affair=project.display_name))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            project = self.env['project.project'].browse(vals.get('project_id'))
            self._check_project_state(project, initial_changed=bool(vals.get('initial_amount')))
            if project.telecom_state == 'draft':
                # Avant le lancement, il n'y a pas de révision : le budget révisé est le budget initial.
                vals['current_amount'] = vals.get('initial_amount', 0.0)
        return super().create(vals_list)

    def write(self, vals):
        if 'project_id' in vals:
            raise UserError(self.env._("Une ligne de budget ne peut pas changer d'affaire."))
        self._check_project_state(self.project_id, initial_changed='initial_amount' in vals)
        if {'initial_amount', 'current_amount'} & set(vals):
            draft = self.filtered(lambda line: line.project_id.telecom_state == 'draft')
            if draft:
                result = True
                for line in draft:
                    initial = vals.get('initial_amount', line.initial_amount)
                    result &= super(TelecomProjectBudgetLine, line).write(dict(vals, current_amount=initial))
                if self - draft:
                    result &= super(TelecomProjectBudgetLine, self - draft).write(vals)
                return result
        return super().write(vals)

    def unlink(self):
        self._check_project_state(self.project_id, deleting=True)
        return super().unlink()
