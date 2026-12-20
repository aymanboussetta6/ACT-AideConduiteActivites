from odoo import fields, models

FINANCE_GROUPS = 'telecom_core.group_telecom_project_manager,telecom_core.group_telecom_finance'


class ProjectProject(models.Model):
    _inherit = 'project.project'

    telecom_hours_validated = fields.Float(string='Heures validées', compute='_compute_telecom_labor',
                                           compute_sudo=True)
    telecom_hours_pending = fields.Float(string='Heures non validées', compute='_compute_telecom_labor',
                                         compute_sudo=True, help='Brouillon ou soumis (hors refusé).')
    telecom_labor_cost = fields.Monetary(
        string='Main-d’œuvre validée', currency_field='telecom_currency_id', compute='_compute_telecom_labor',
        compute_sudo=True, groups=FINANCE_GROUPS,
        help='Coût des heures validées, au coût horaire figé sur chaque ligne.')
    telecom_labor_cost_pending = fields.Monetary(
        string='Main-d’œuvre non validée', currency_field='telecom_currency_id', compute='_compute_telecom_labor',
        compute_sudo=True, groups=FINANCE_GROUPS)
    telecom_labor_cost_missing_count = fields.Integer(
        string='Lignes sans coût horaire', compute='_compute_telecom_labor', compute_sudo=True, groups=FINANCE_GROUPS)

    def _telecom_labor_figures(self):
        """{affaire: (heures validées, heures non validées, coût validé, coût non validé, lignes sans coût)}"""
        result = {}
        if not self.ids:
            return result
        groups = self.env['account.analytic.line'].sudo()._read_group(
            [('project_id', 'in', self.ids), ('telecom_is_affair', '=', True), ('telecom_state', '!=', 'rejected')],
            ['project_id', 'telecom_state', 'telecom_cost_missing'], ['unit_amount:sum', 'amount:sum', '__count'])
        for project, state, missing, hours, amount, count in groups:
            figures = result.setdefault(project.id, [0.0, 0.0, 0.0, 0.0, 0])
            if state == 'validated':
                figures[0] += hours
                figures[2] += -amount
            else:
                figures[1] += hours
                figures[3] += -amount
            if missing:
                figures[4] += count
        return result

    def _compute_telecom_labor(self):
        figures = self._telecom_labor_figures()
        for project in self:
            hours_ok, hours_pending, cost_ok, cost_pending, missing = figures.get(project.id, (0.0, 0.0, 0.0, 0.0, 0))
            project.telecom_hours_validated = hours_ok
            project.telecom_hours_pending = hours_pending
            project.telecom_labor_cost = cost_ok
            project.telecom_labor_cost_pending = cost_pending
            project.telecom_labor_cost_missing_count = missing

    def _telecom_margin_sources_missing(self):
        return [source for source in super()._telecom_margin_sources_missing() if source != self.env._('pointage')]

    def _telecom_margin_limit_items(self):
        items = super()._telecom_margin_limit_items()
        hours_ok, hours_pending, _cost_ok, _cost_pending, missing = \
            self._telecom_labor_figures().get(self._origin.id or self.id, (0.0, 0.0, 0.0, 0.0, 0))
        if hours_pending:
            items.append(self.env._('%(hours)s h de pointage non validées', hours=round(hours_pending, 2)))
        if missing:
            items.append(self.env._('%(count)s ligne(s) de temps sans coût horaire', count=missing))
        return items

    def action_telecom_open_timesheets(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('telecom_timesheet.telecom_timesheet_action')
        action.update(domain=[('project_id', '=', self.id)],
                      context={'default_project_id': self.id, 'search_default_group_state': 1})
        return action
