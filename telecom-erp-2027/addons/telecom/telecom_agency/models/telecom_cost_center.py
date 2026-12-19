from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError


class TelecomCostCenter(models.Model):
    """Centre de coûts d'une agence.

    Chaque centre de coûts a son compte analytique dans le plan « Centres de coûts » : les montants
    (heures, achats, factures) y sont imputés par l'analytique native d'Odoo. Le compte analytique est
    créé et tenu à jour automatiquement (nom, code, archivage).
    """
    _name = 'telecom.cost.center'
    _inherit = ['telecom.audit.mixin']
    _description = 'Centre de coûts'
    _order = 'agency_id, code'
    _rec_names_search = ['code', 'name']

    _telecom_audit_fields = ('name', 'code', 'agency_id', 'manager_id', 'analytic_account_id', 'active')

    name = fields.Char(string='Nom', required=True)
    code = fields.Char(string='Code', required=True, help='Code unique, repris dans le compte analytique.')
    agency_id = fields.Many2one('telecom.agency', string='Agence', required=True, index=True,
                                ondelete='restrict', domain="[('kind', '=', 'agency')]")
    manager_id = fields.Many2one('res.users', string='Responsable', domain="[('share', '=', False)]")
    analytic_account_id = fields.Many2one('account.analytic.account', string='Compte analytique',
                                          readonly=True, copy=False, index=True, ondelete='restrict')
    company_id = fields.Many2one(related='agency_id.company_id', store=True)
    active = fields.Boolean(string='Actif', default=True)
    description = fields.Text(string='Description')

    _code_unique = models.Constraint('UNIQUE(code)', 'Ce code de centre de coûts existe déjà.')
    _analytic_account_unique = models.Constraint(
        'UNIQUE(analytic_account_id)', 'Ce compte analytique est déjà utilisé par un autre centre de coûts.')

    @api.depends('code', 'name')
    def _compute_display_name(self):
        for center in self:
            center.display_name = f'[{center.code}] {center.name}' if center.code else center.name

    @api.model
    def _get_analytic_plan(self):
        plan = self.env.ref('telecom_agency.analytic_plan_cost_centers', raise_if_not_found=False)
        if not plan:
            raise UserError(self.env._('Le plan analytique « Centres de coûts » est introuvable.'))
        return plan

    @api.constrains('agency_id')
    def _check_agency_kind(self):
        for center in self:
            if center.agency_id.kind != 'agency':
                raise ValidationError(self.env._(
                    '%(center)s : un centre de coûts appartient à une agence, pas à une direction.',
                    center=center.display_name))

    @api.constrains('analytic_account_id')
    def _check_analytic_plan(self):
        plan = self._get_analytic_plan()
        for center in self:
            if center.analytic_account_id and center.analytic_account_id.plan_id != plan:
                raise ValidationError(self.env._(
                    '%(center)s : le compte analytique doit appartenir au plan « Centres de coûts ».',
                    center=center.display_name))

    @api.model_create_multi
    def create(self, vals_list):
        plan = self._get_analytic_plan()
        Account = self.env['account.analytic.account'].sudo()
        for vals in vals_list:
            if vals.get('code'):
                vals['code'] = vals['code'].strip().upper()
            if not vals.get('analytic_account_id'):
                agency = self.env['telecom.agency'].browse(vals.get('agency_id'))
                vals['analytic_account_id'] = Account.create({
                    'name': vals.get('name'),
                    'code': vals.get('code'),
                    'plan_id': plan.id,
                    'company_id': agency.company_id.id or False,
                }).id
        return super().create(vals_list)

    def write(self, vals):
        if vals.get('code'):
            vals['code'] = vals['code'].strip().upper()
        result = super().write(vals)
        sync = {key: vals[key] for key in ('name', 'code', 'active') if key in vals}
        if sync:
            self.analytic_account_id.sudo().write(sync)
        return result

    def unlink(self):
        accounts = self.analytic_account_id.sudo()
        # Un centre déjà mouvementé en analytique s'archive, il ne se supprime pas.
        column = self._get_analytic_plan()._column_name()
        if accounts and self.env['account.analytic.line'].sudo().search_count(
                [(column, 'in', accounts.ids)], limit=1):
            raise UserError(self.env._(
                'Ce centre de coûts a déjà des imputations analytiques : archivez-le au lieu de le supprimer.'))
        result = super().unlink()
        accounts.unlink()
        return result
