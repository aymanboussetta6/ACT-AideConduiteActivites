from odoo import api, fields, models
from odoo.exceptions import ValidationError

AGENCY_KINDS = [
    ('direction', 'Direction'),
    ('agency', 'Agence'),
]


class TelecomAgency(models.Model):
    """Direction ou agence opérationnelle.

    Une direction regroupe des agences (et éventuellement d'autres directions). Les documents métier
    (affaires, production, pointage…) appartiennent toujours à une agence ; un utilisateur autorisé sur
    une direction voit toutes les agences qui en dépendent.
    """
    _name = 'telecom.agency'
    _inherit = ['telecom.audit.mixin']
    _description = 'Agence ou direction'
    _parent_name = 'parent_id'
    _parent_store = True
    _rec_name = 'complete_name'
    _order = 'complete_name'

    _telecom_audit_fields = ('name', 'code', 'kind', 'parent_id', 'manager_id', 'active')

    name = fields.Char(string='Nom', required=True)
    code = fields.Char(string='Code', required=True, help='Code court et unique, ex. MRS, LYO, DSUD.')
    kind = fields.Selection(AGENCY_KINDS, string='Type', required=True, default='agency')
    parent_id = fields.Many2one('telecom.agency', string='Rattachée à', index=True, ondelete='restrict',
                                domain="[('kind', '=', 'direction'), ('id', '!=', id)]")
    parent_path = fields.Char(index=True)
    child_ids = fields.One2many('telecom.agency', 'parent_id', string='Entités rattachées')
    complete_name = fields.Char(string='Nom complet', compute='_compute_complete_name', store=True,
                                recursive=True)
    manager_id = fields.Many2one('res.users', string='Directeur / responsable', index=True,
                                 domain="[('share', '=', False)]")
    partner_id = fields.Many2one('res.partner', string='Adresse',
                                 help="Adresse de l'agence (contact de type adresse de la société).")
    company_id = fields.Many2one('res.company', string='Société', required=True,
                                 default=lambda self: self.env.company)
    cost_center_ids = fields.One2many('telecom.cost.center', 'agency_id', string='Centres de coûts')
    cost_center_count = fields.Integer(compute='_compute_counts', string='Nombre de centres de coûts')
    user_ids = fields.Many2many('res.users', 'telecom_agency_res_users_rel', 'agency_id', 'user_id',
                                string='Utilisateurs autorisés')
    employee_count = fields.Integer(compute='_compute_counts', string="Nombre d'employés")
    active = fields.Boolean(string='Active', default=True)
    note = fields.Text(string='Notes')

    _code_unique = models.Constraint('UNIQUE(code)', "Ce code d'agence existe déjà.")

    @api.depends('name', 'parent_id.complete_name')
    def _compute_complete_name(self):
        for agency in self:
            if agency.parent_id:
                agency.complete_name = f'{agency.parent_id.complete_name} / {agency.name}'
            else:
                agency.complete_name = agency.name

    def _compute_counts(self):
        cost_centers = dict(self.env['telecom.cost.center']._read_group(
            [('agency_id', 'in', self.ids)], ['agency_id'], ['__count']))
        employees = dict(self.env['hr.employee']._read_group(
            [('agency_id', 'in', self.ids)], ['agency_id'], ['__count']))
        for agency in self:
            agency.cost_center_count = cost_centers.get(agency, 0)
            agency.employee_count = employees.get(agency, 0)

    @api.constrains('parent_id')
    def _check_parent(self):
        if self._has_cycle():
            raise ValidationError(self.env._('Une agence ne peut pas être rattachée à elle-même, '
                                             'directement ou indirectement.'))
        for agency in self:
            if agency.parent_id and agency.parent_id.kind != 'direction':
                raise ValidationError(self.env._(
                    '%(agency)s : une entité ne peut être rattachée qu’à une direction.',
                    agency=agency.name))

    @api.constrains('kind')
    def _check_kind(self):
        for agency in self:
            if agency.kind == 'agency' and agency.child_ids:
                raise ValidationError(self.env._(
                    '%(agency)s a des entités rattachées : elle doit rester une direction.', agency=agency.name))

    @staticmethod
    def _normalize_code(vals):
        if vals.get('code'):
            vals['code'] = vals['code'].strip().upper()
        return vals

    @api.model_create_multi
    def create(self, vals_list):
        agencies = super().create([self._normalize_code(vals) for vals in vals_list])
        # La direction générale voit toutes les agences : la liste mise en cache doit être recalculée.
        self._invalidate_access_rules()
        return agencies

    def write(self, vals):
        result = super().write(self._normalize_code(vals))
        if {'user_ids', 'parent_id', 'kind', 'active'} & set(vals):
            self._invalidate_access_rules()
        return result

    def unlink(self):
        result = super().unlink()
        self._invalidate_access_rules()
        return result

    @api.model
    def _invalidate_access_rules(self):
        """Les domaines de droits par agence (``child_of user.telecom_agency_ids``) sont évalués puis mis en
        cache par utilisateur : à vider dès qu'une autorisation ou la hiérarchie change."""
        self.env['res.users'].invalidate_model(['telecom_visible_agency_ids'])
        self.env.transaction.invalidate_access_cache()
        self.env.transaction.invalidate_ormcache()

    def _get_operational_agencies(self):
        """Agences (type « agence ») de ces entités et de toutes les entités rattachées."""
        return self.search([('id', 'child_of', self.ids), ('kind', '=', 'agency')])

    def action_open_cost_centers(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Centres de coûts'),
            'res_model': 'telecom.cost.center',
            'view_mode': 'list,form',
            'domain': [('agency_id', '=', self.id)],
            'context': {'default_agency_id': self.id},
        }

    def action_open_employees(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Employés'),
            'res_model': 'hr.employee',
            'view_mode': 'list,form',
            'domain': [('agency_id', '=', self.id)],
            'context': {'default_agency_id': self.id},
        }
