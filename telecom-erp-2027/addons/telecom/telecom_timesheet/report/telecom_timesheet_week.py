from odoo import fields, models, tools


class TelecomTimesheetWeek(models.Model):
    """Heures pointées par employé et par semaine, et heures supplémentaires au-delà de la durée de référence
    de la société (RG-16). Toutes les lignes de temps comptent, affaires ou non, sauf les lignes refusées."""
    _name = 'telecom.timesheet.week'
    _description = 'Heures par semaine'
    _auto = False
    _order = 'week_start desc, employee_id'

    employee_id = fields.Many2one('hr.employee', string='Employé', readonly=True)
    agency_id = fields.Many2one('telecom.agency', string='Agence', readonly=True)
    company_id = fields.Many2one('res.company', string='Société', readonly=True)
    week_start = fields.Date(string='Semaine du', readonly=True)
    hours = fields.Float(string='Heures pointées', readonly=True)
    hours_validated = fields.Float(string='dont validées', readonly=True)
    reference_hours = fields.Float(string='Durée de référence', readonly=True)
    overtime_hours = fields.Float(string='Heures supplémentaires', readonly=True)

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute(f"""
            CREATE OR REPLACE VIEW {self._table} AS (
                SELECT MIN(l.id) AS id,
                       l.employee_id,
                       e.agency_id,
                       l.company_id,
                       date_trunc('week', l.date)::date AS week_start,
                       SUM(l.unit_amount) AS hours,
                       COALESCE(SUM(l.unit_amount) FILTER (WHERE l.telecom_state = 'validated'), 0) AS hours_validated,
                       COALESCE(c.telecom_weekly_hours, 35.0) AS reference_hours,
                       GREATEST(SUM(l.unit_amount) - COALESCE(c.telecom_weekly_hours, 35.0), 0) AS overtime_hours
                  FROM account_analytic_line l
                  JOIN hr_employee e ON e.id = l.employee_id
                  JOIN res_company c ON c.id = l.company_id
                 WHERE l.project_id IS NOT NULL
                   AND COALESCE(l.telecom_state, 'draft') != 'rejected'
                 GROUP BY l.employee_id, e.agency_id, l.company_id, date_trunc('week', l.date), c.telecom_weekly_hours
            )
        """)
