from odoo import api, fields, models
from odoo.addons.telecom_core.models.telecom_workflow_mixin import CTX_TRANSITION
from odoo.exceptions import AccessError, UserError, ValidationError

TIMESHEET_STATES = [
    ('draft', 'Brouillon'),
    ('submitted', 'Soumis'),
    ('validated', 'Validé'),
    ('rejected', 'Refusé'),
]
TRANSITIONS = {
    'draft': ('submitted',),
    'submitted': ('validated', 'rejected', 'draft'),
    'rejected': ('submitted',),
}
# Une ligne ne se modifie qu'en brouillon ou refusée (à corriger).
EDITABLE_STATES = ('draft', 'rejected')
# Champs métier d'une ligne de temps d'affaire (verrouillés hors brouillon / refusé).
LOCKED_FIELDS = {
    'date', 'unit_amount', 'employee_id', 'user_id', 'project_id', 'task_id', 'name', 'amount', 'account_id',
    'telecom_site_id', 'telecom_activity_id', 'telecom_time_start', 'telecom_time_end', 'telecom_break_hours',
    'telecom_hourly_cost', 'telecom_cost_missing',
}
AUDITED_FIELDS = ('date', 'unit_amount', 'employee_id', 'project_id', 'task_id', 'telecom_activity_id',
                  'telecom_time_start', 'telecom_time_end', 'telecom_break_hours')
TIME_FIELDS = ('telecom_time_start', 'telecom_time_end', 'telecom_break_hours')
COST_GROUPS = 'telecom_core.group_telecom_finance,telecom_core.group_telecom_management'
PM_GROUP = 'telecom_core.group_telecom_project_manager'


class AccountAnalyticLine(models.Model):
    """Ligne de temps (pointage) : extension des lignes de temps d'Odoo pour les affaires.

    Les règles (circuit de validation, verrouillage, coût figé, historique) ne s'appliquent qu'aux lignes de temps
    d'une affaire ; les autres lignes analytiques gardent le fonctionnement standard.
    """
    _inherit = 'account.analytic.line'

    telecom_is_affair = fields.Boolean(string="Pointage d'affaire", compute='_compute_telecom_is_affair',
                                       store=True, index=True)
    telecom_agency_id = fields.Many2one('telecom.agency', string='Agence', compute='_compute_telecom_is_affair',
                                        store=True, index=True)
    telecom_cost_center_id = fields.Many2one('telecom.cost.center', string='Centre de coûts',
                                             compute='_compute_telecom_is_affair', store=True)
    telecom_site_id = fields.Many2one('telecom.project.site', string='Site', index=True, ondelete='restrict',
                                      compute='_compute_telecom_site_id', store=True, readonly=False,
                                      domain="[('project_id', '=', project_id)]")
    telecom_activity_id = fields.Many2one('telecom.activity', string="Type d'activité", index=True,
                                          ondelete='restrict')
    telecom_time_start = fields.Float(string='Début', help='Heure de début (ex. 7,5 = 7 h 30).')
    telecom_time_end = fields.Float(string='Fin', help='Heure de fin ; une fin avant le début passe minuit.')
    telecom_break_hours = fields.Float(string='Pause (h)')
    telecom_state = fields.Selection(TIMESHEET_STATES, string='Statut', default='draft', readonly=True,
                                     copy=False, index=True)
    telecom_submission_date = fields.Datetime(string='Soumis le', readonly=True, copy=False)
    telecom_validated_by_id = fields.Many2one('res.users', string='Validé par', readonly=True, copy=False)
    telecom_validation_date = fields.Datetime(string='Validé le', readonly=True, copy=False)
    telecom_rejection_comment = fields.Text(string='Motif du refus', readonly=True, copy=False)
    telecom_hourly_cost = fields.Monetary(string='Coût horaire figé', readonly=True, copy=False,
                                         currency_field='currency_id', groups=COST_GROUPS)
    telecom_cost_missing = fields.Boolean(string='Coût horaire manquant', readonly=True, copy=False,
                                          help="Aucun coût horaire chargé n'était défini pour l'employé à cette date.")
    telecom_correction_of_id = fields.Many2one('account.analytic.line', string='Correction de', readonly=True,
                                               copy=False, index='btree_not_null', ondelete='restrict')
    telecom_is_counter_line = fields.Boolean(string='Contre-ligne', readonly=True, copy=False)

    # --- Calculs ------------------------------------------------------------------------------

    @api.depends('project_id.telecom_affair_type', 'project_id.agency_id', 'project_id.cost_center_id')
    def _compute_telecom_is_affair(self):
        for line in self:
            project = line.project_id
            is_affair = bool(project.telecom_affair_type)
            line.telecom_is_affair = is_affair
            line.telecom_agency_id = project.agency_id if is_affair else False
            line.telecom_cost_center_id = project.cost_center_id if is_affair else False

    @api.depends('task_id')
    def _compute_telecom_site_id(self):
        for line in self:
            if line.task_id.telecom_site_id:
                line.telecom_site_id = line.task_id.telecom_site_id

    @api.model
    def _telecom_duration(self, start, end, pause):
        """Durée entre deux heures ; une fin avant le début passe minuit (travail de nuit)."""
        if end <= start:
            end += 24.0
        return end - start - (pause or 0.0)

    @api.onchange('telecom_time_start', 'telecom_time_end', 'telecom_break_hours')
    def _onchange_telecom_times(self):
        if self.telecom_time_start or self.telecom_time_end:
            self.unit_amount = self._telecom_duration(
                self.telecom_time_start, self.telecom_time_end, self.telecom_break_hours)

    # --- Contrôles ----------------------------------------------------------------------------

    @api.constrains('telecom_time_start', 'telecom_time_end', 'telecom_break_hours', 'unit_amount')
    def _check_telecom_times(self):
        for line in self.filtered('telecom_is_affair'):
            start, end, pause = line.telecom_time_start, line.telecom_time_end, line.telecom_break_hours
            if not (0 <= start < 24 and 0 <= end < 24) or pause < 0:
                raise ValidationError(self.env._('Heures de début, de fin ou de pause invalides.'))
            if (start or end) and not line.telecom_is_counter_line:
                duration = self._telecom_duration(start, end, pause)
                if duration <= 0:
                    raise ValidationError(self.env._('La pause dépasse la durée travaillée.'))
                if abs(duration - line.unit_amount) > 0.01:
                    raise ValidationError(self.env._(
                        'La durée (%(hours)s h) ne correspond pas aux heures de début, de fin et de pause.',
                        hours=line.unit_amount))

    @api.constrains('telecom_site_id', 'task_id', 'project_id')
    def _check_telecom_site(self):
        for line in self.filtered('telecom_site_id'):
            if line.telecom_site_id.project_id != line.project_id:
                raise ValidationError(self.env._('Le site doit appartenir à l’affaire pointée.'))
            if line.task_id.telecom_site_id and line.task_id.telecom_site_id != line.telecom_site_id:
                raise ValidationError(self.env._('Le site doit être celui de l’intervention.'))

    # --- Coût horaire -------------------------------------------------------------------------

    def _telecom_cost_rate(self):
        self.ensure_one()
        return self.env['telecom.employee.cost']._find(self.employee_id, self.date).hourly_cost

    def _hourly_cost(self):
        if self.project_id.telecom_affair_type:
            return self._telecom_cost_rate() or 0.0
        return super()._hourly_cost()

    def _timesheet_postprocess_values(self, values):
        recost = 'date' in values and not any(f in values for f in ('unit_amount', 'employee_id', 'account_id'))
        if recost:
            # Odoo ne recalcule le coût qu'au changement de durée ou d'employé ; le tarif dépend aussi de la date.
            values = dict(values, unit_amount=None)
        result = super()._timesheet_postprocess_values(values)
        for line in self.sudo().filtered('telecom_is_affair'):
            if 'amount' in result[line.id]:
                rate = line._telecom_cost_rate()
                result[line.id].update({'telecom_hourly_cost': rate, 'telecom_cost_missing': not rate})
        return result

    # --- Écritures ----------------------------------------------------------------------------

    @api.model
    def _telecom_apply_times(self, vals, line=None):
        if not any(fname in vals for fname in TIME_FIELDS):
            return vals
        def value(fname):
            return vals[fname] if fname in vals else (line[fname] if line else 0.0)
        start, end, pause = value('telecom_time_start'), value('telecom_time_end'), value('telecom_break_hours')
        if start or end:
            vals = dict(vals, unit_amount=self._telecom_duration(start or 0.0, end or 0.0, pause or 0.0))
        return vals

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.context.get(CTX_TRANSITION):
            for vals in vals_list:
                if vals.get('telecom_state', 'draft') != 'draft':
                    raise UserError(self.env._('Une ligne de temps se crée en brouillon.'))
        vals_list = [self._telecom_apply_times(vals) for vals in vals_list]
        lines = super().create(vals_list)
        self.env['telecom.audit.log']._log(lines.filtered('telecom_is_affair'), 'create')
        return lines

    def write(self, vals):
        if not self.env.context.get(CTX_TRANSITION):
            if 'telecom_state' in vals:
                raise UserError(self.env._(
                    "Le statut d'une ligne de temps ne change que par le circuit de validation."))
            locked = self.filtered(lambda line: line.telecom_is_affair and line.telecom_state not in EDITABLE_STATES)
            if locked and set(vals) & LOCKED_FIELDS:
                raise UserError(self.env._(
                    'La ligne de temps du %(date)s (%(employee)s) est « %(state)s » : elle ne se modifie plus.',
                    date=locked[0].date, employee=locked[0].employee_id.name,
                    state=dict(TIMESHEET_STATES)[locked[0].telecom_state]))
        if any(fname in vals for fname in TIME_FIELDS) and len(self) > 1:
            for line in self:
                line.write(vals)
            return True
        if any(fname in vals for fname in TIME_FIELDS):
            vals = self._telecom_apply_times(vals, self)
        audited = [fname for fname in AUDITED_FIELDS if fname in vals]
        affair_lines = self.filtered('telecom_is_affair')
        before = {line.id: {f: line._telecom_audit_value(f) for f in audited} for line in affair_lines}
        result = super().write(vals)
        changes = {}
        for line in affair_lines:
            diff = [(f, before[line.id][f], line._telecom_audit_value(f)) for f in audited
                    if before[line.id][f] != line._telecom_audit_value(f)]
            if diff:
                changes[line.id] = diff
        if changes:
            self.env['telecom.audit.log']._log(self.browse(list(changes)), 'write', changes=changes)
        return result

    def _telecom_audit_value(self, fname):
        value = self[fname]
        if isinstance(value, models.BaseModel):
            return value.display_name or ''
        return '' if value is False or value is None else str(value)

    def unlink(self):
        not_deletable = self.filtered(lambda line: line.telecom_is_affair and line.telecom_state not in EDITABLE_STATES)
        if not_deletable:
            raise UserError(self.env._(
                'Une ligne de temps soumise ou validée ne se supprime pas (ligne du %(date)s).',
                date=not_deletable[0].date))
        self.env['telecom.audit.log']._log(self.filtered('telecom_is_affair'), 'unlink')
        return super().unlink()

    # --- Circuit de validation ----------------------------------------------------------------

    def _telecom_affair_lines(self):
        others = self.filtered(lambda line: not line.telecom_is_affair)
        if others:
            raise UserError(self.env._('Le circuit de validation ne concerne que les pointages d’affaires.'))
        return self

    def _telecom_set_state(self, new_state, comment=None, extra=None):
        labels = dict(TIMESHEET_STATES)
        changes = {}
        for line in self:
            if new_state not in TRANSITIONS.get(line.telecom_state, ()):
                raise UserError(self.env._(
                    'Ligne du %(date)s (%(employee)s) : passage de « %(old)s » à « %(new)s » non autorisé.',
                    date=line.date, employee=line.employee_id.name, old=labels[line.telecom_state],
                    new=labels[new_state]))
            changes[line.id] = [('telecom_state', labels[line.telecom_state], labels[new_state])]
        self.with_context(**{CTX_TRANSITION: True}).write(dict(extra or {}, telecom_state=new_state))
        self.env['telecom.audit.log']._log(self, 'state', changes=changes, comment=comment)

    def _telecom_check_approver(self, action):
        if not self.env.user.has_group(PM_GROUP):
            raise AccessError(self.env._(
                'Seul un responsable d’affaires peut %(action)s des heures.', action=action))

    def _telecom_check_owner_or_approver(self):
        if self.env.user.has_group(PM_GROUP):
            return
        if any(line.user_id != self.env.user for line in self):
            raise AccessError(self.env._('Vous ne pouvez soumettre que vos propres heures.'))

    def action_telecom_submit(self):
        lines = self._telecom_affair_lines()
        lines._telecom_check_owner_or_approver()
        for line in lines:
            if line.unit_amount <= 0:
                raise UserError(self.env._('Ligne du %(date)s : durée nulle.', date=line.date))
            if not line.telecom_activity_id:
                raise UserError(self.env._(
                    'Ligne du %(date)s : indiquer le type d’activité.', date=line.date))
            if line.telecom_activity_id.timesheet_requires_task and not line.task_id:
                raise UserError(self.env._(
                    'Ligne du %(date)s : l’activité « %(activity)s » demande l’intervention.',
                    date=line.date, activity=line.telecom_activity_id.name))
        lines._telecom_set_state('submitted', extra={'telecom_submission_date': fields.Datetime.now(),
                                                     'telecom_rejection_comment': False})
        return True

    def action_telecom_withdraw(self):
        lines = self._telecom_affair_lines()
        lines._telecom_check_owner_or_approver()
        lines._telecom_set_state('draft')
        return True

    def action_telecom_validate(self):
        lines = self._telecom_affair_lines()
        lines._telecom_check_approver('valider')
        if not self.env.user.has_group('telecom_core.group_telecom_management'):
            own = lines.filtered(lambda line: line.employee_id.user_id == self.env.user)
            if own:
                raise AccessError(self.env._('Vos propres heures sont validées par un autre responsable.'))
        lines._telecom_set_state('validated', extra={'telecom_validated_by_id': self.env.uid,
                                                     'telecom_validation_date': fields.Datetime.now()})
        return True

    def _telecom_reject(self, comment):
        lines = self._telecom_affair_lines()
        lines._telecom_check_approver('refuser')
        if not comment:
            raise UserError(self.env._('Un refus doit être motivé.'))
        lines._telecom_set_state('rejected', comment=comment, extra={'telecom_rejection_comment': comment})
        return True

    def action_telecom_open_reject_wizard(self):
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Refuser des heures'),
            'res_model': 'telecom.timesheet.reject.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_line_ids': self.ids},
        }

    def action_telecom_correct(self):
        """Correction d'une ligne validée : contre-ligne validée (mêmes heures en négatif, même coût) et nouvelle
        ligne en brouillon à corriger puis soumettre. La ligne d'origine reste inchangée (RG-15)."""
        lines = self._telecom_affair_lines()
        lines._telecom_check_approver('corriger')
        new_lines = self.browse()
        for line in lines:
            if line.telecom_state != 'validated' or line.telecom_is_counter_line:
                raise UserError(self.env._('Seule une ligne validée (hors contre-ligne) se corrige.'))
            if self.search_count([('telecom_correction_of_id', '=', line.id), ('telecom_is_counter_line', '=', True)]):
                raise UserError(self.env._('La ligne du %(date)s a déjà été corrigée.', date=line.date))
            sudo_line = line.sudo()
            common = {
                'date': line.date, 'employee_id': line.employee_id.id, 'project_id': line.project_id.id,
                'task_id': line.task_id.id, 'telecom_site_id': line.telecom_site_id.id,
                'telecom_activity_id': line.telecom_activity_id.id, 'telecom_correction_of_id': line.id,
            }
            counter = self.with_context(**{CTX_TRANSITION: True}).create(dict(
                common, name=self.env._('Annulation : %(name)s', name=line.name), unit_amount=-line.unit_amount,
                telecom_is_counter_line=True))
            # Même coût que la ligne d'origine, quel que soit le tarif en vigueur aujourd'hui.
            counter.sudo().with_context(**{CTX_TRANSITION: True}).write({
                'amount': -sudo_line.amount, 'telecom_hourly_cost': sudo_line.telecom_hourly_cost,
                'telecom_cost_missing': sudo_line.telecom_cost_missing,
            })
            counter._telecom_set_state('submitted')
            counter._telecom_set_state('validated', comment=self.env._('Contre-ligne de correction'),
                                       extra={'telecom_validated_by_id': self.env.uid,
                                              'telecom_validation_date': fields.Datetime.now()})
            new_lines |= self.create(dict(
                common, name=line.name, unit_amount=line.unit_amount,
                telecom_time_start=line.telecom_time_start, telecom_time_end=line.telecom_time_end,
                telecom_break_hours=line.telecom_break_hours))
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Lignes à corriger'),
            'res_model': 'account.analytic.line',
            'view_mode': 'list,form',
            'views': [(self.env.ref('telecom_timesheet.telecom_timesheet_view_list').id, 'list'), (False, 'form')],
            'domain': [('id', 'in', new_lines.ids)],
        }
