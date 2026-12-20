from datetime import date

from odoo.addons.telecom_project.tests.common import TelecomProjectCase
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import new_test_user, tagged


@tagged('post_install', '-at_install', 'telecom')
class TestTelecomTimesheet(TelecomProjectCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user_finance = new_test_user(
            cls.env, login='cdg', name='Contrôle de gestion', groups='telecom_core.group_telecom_finance',
            telecom_agency_ids=[(6, 0, cls.mrs.ids)], telecom_agency_id=cls.mrs.id)
        cls.tech_employee.user_id = cls.user_tech_mrs
        cls.pm_employee = cls.env['hr.employee'].create({
            'name': "Responsable d'affaires", 'agency_id': cls.mrs.id, 'user_id': cls.user_pm_mrs.id})
        cls.affair = cls.create_affair('Affaire pointage')
        cls.affair.action_telecom_start()
        cls.site = cls.env['telecom.project.site'].create({'project_id': cls.affair.id, 'code': 'S1', 'name': 'Site 1'})
        cls.task = cls.env['project.task'].create({
            'name': 'Tirage câble', 'project_id': cls.affair.id, 'telecom_site_id': cls.site.id,
            'telecom_technician_id': cls.tech_employee.id})
        Activity = cls.env['telecom.activity']
        cls.act_field = Activity.create({'name': 'Travaux fibre', 'code': 'T-FIB', 'timesheet_requires_task': True})
        cls.act_office = Activity.create({'name': 'Préparation', 'code': 'T-PREP', 'category': 'study'})
        Cost = cls.env['telecom.employee.cost']
        cls.cost_2026 = Cost.create({'employee_id': cls.tech_employee.id, 'hourly_cost': 30.0,
                                     'date_start': date(2026, 1, 1), 'date_end': date(2026, 12, 31)})
        Cost.create({'employee_id': cls.tech_employee.id, 'hourly_cost': 35.0, 'date_start': date(2027, 1, 1)})
        Cost.create({'employee_id': cls.pm_employee.id, 'hourly_cost': 50.0, 'date_start': date(2026, 1, 1)})

    def new_line(self, user=None, employee=None, **values):
        vals = {
            'project_id': self.affair.id, 'task_id': self.task.id, 'employee_id': (employee or self.tech_employee).id,
            'date': date(2026, 6, 1), 'name': 'Tirage', 'telecom_activity_id': self.act_field.id,
            'telecom_time_start': 8.0, 'telecom_time_end': 17.0, 'telecom_break_hours': 1.0,
        }
        vals.update(values)
        Line = self.env['account.analytic.line']
        return (Line.with_user(user) if user else Line).create(vals)

    def test_duration_from_times(self):
        line = self.new_line()
        self.assertEqual(line.unit_amount, 8.0)
        self.assertEqual(line.telecom_site_id, self.site)
        night = self.new_line(telecom_time_start=22.0, telecom_time_end=6.0, telecom_break_hours=0.5)
        self.assertEqual(night.unit_amount, 7.5)
        line.write({'telecom_time_end': 18.0})
        self.assertEqual(line.unit_amount, 9.0)
        with self.assertRaises(ValidationError):
            self.new_line(telecom_time_start=8.0, telecom_time_end=9.0, telecom_break_hours=2.0)
        with self.assertRaises(ValidationError):
            line.unit_amount = 3.0  # incohérent avec début / fin
        other = self.create_affair('Autre affaire')
        other_site = self.env['telecom.project.site'].create({'project_id': other.id, 'code': 'X', 'name': 'X'})
        with self.assertRaises(ValidationError):
            self.new_line(task_id=False, telecom_site_id=other_site.id)

    def test_cost_frozen_by_period(self):
        line = self.new_line()
        self.assertEqual((line.amount, line.telecom_hourly_cost, line.telecom_cost_missing), (-240.0, 30.0, False))
        line_2027 = self.new_line(date=date(2027, 2, 1))
        self.assertEqual(line_2027.amount, -280.0)
        # Un nouveau tarif ne revalorise pas les heures déjà pointées (RG-17).
        self.cost_2026.hourly_cost = 40.0
        self.assertEqual(line.amount, -240.0)
        # Un changement de date d'une ligne en brouillon reprend le tarif de la nouvelle date.
        line.date = date(2027, 3, 1)
        self.assertEqual(line.amount, -280.0)
        with self.assertRaises(ValidationError):
            self.env['telecom.employee.cost'].create({
                'employee_id': self.tech_employee.id, 'hourly_cost': 20.0, 'date_start': date(2026, 6, 1),
                'date_end': date(2027, 6, 1)})
        no_cost = self.new_line(employee=self.tech_employee_2)
        self.assertEqual((no_cost.amount, no_cost.telecom_cost_missing), (0.0, True))
        self.affair.invalidate_recordset()
        self.assertIn('sans coût horaire', self.affair.telecom_margin_limits)

    def test_workflow(self):
        line = self.new_line(user=self.user_tech_mrs, telecom_activity_id=False)
        with self.assertRaises(UserError):
            line.action_telecom_submit()  # type d'activité manquant
        line.telecom_activity_id = self.act_field
        line.task_id = False
        with self.assertRaises(UserError):
            line.action_telecom_submit()  # l'activité terrain demande l'intervention
        line.task_id = self.task
        line.action_telecom_submit()
        self.assertEqual(line.telecom_state, 'submitted')
        with self.assertRaises(UserError):
            line.unit_amount = 4.0
        with self.assertRaises(UserError):
            line.unlink()
        with self.assertRaises(AccessError):
            line.action_telecom_validate()
        as_pm = line.with_user(self.user_pm_mrs)
        as_pm.action_telecom_validate()
        self.assertEqual((line.telecom_state, line.telecom_validated_by_id), ('validated', self.user_pm_mrs))
        with self.assertRaises(UserError):
            as_pm.action_telecom_validate()  # une ligne n'est validée qu'une fois (RG-14)
        with self.assertRaises(UserError):
            as_pm.action_telecom_withdraw()
        with self.assertRaises(UserError):
            line.sudo().name = 'Modifié'
        logs = self.env['telecom.audit.log'].search([
            ('model', '=', 'account.analytic.line'), ('res_id', '=', line.id), ('operation', '=', 'state')], order='id')
        self.assertEqual(logs.mapped('new_value'), ['Soumis', 'Validé'])

    def test_reject_and_resubmit(self):
        line = self.new_line(user=self.user_tech_mrs)
        line.action_telecom_submit()
        wizard = self.env['telecom.timesheet.reject.wizard'].with_user(self.user_pm_mrs).create({
            'line_ids': [(6, 0, line.ids)], 'comment': 'Pause non déclarée'})
        wizard.action_confirm()
        self.assertEqual((line.telecom_state, line.telecom_rejection_comment), ('rejected', 'Pause non déclarée'))
        line.with_user(self.user_tech_mrs).write({'telecom_break_hours': 1.5})
        self.assertEqual(line.unit_amount, 7.5)
        line.with_user(self.user_tech_mrs).action_telecom_submit()
        self.assertEqual((line.telecom_state, line.telecom_rejection_comment), ('submitted', False))
        with self.assertRaises(UserError):
            line.with_user(self.user_pm_mrs)._telecom_reject('')

    def test_own_hours_validated_by_someone_else(self):
        line = self.new_line(employee=self.pm_employee, task_id=False, telecom_activity_id=self.act_office.id)
        line.with_user(self.user_pm_mrs).action_telecom_submit()
        with self.assertRaises(AccessError):
            line.with_user(self.user_pm_mrs).action_telecom_validate()
        line.with_user(self.user_management).action_telecom_validate()
        self.assertEqual(line.telecom_state, 'validated')

    def test_correction_by_counter_line(self):
        line = self.new_line()
        line.action_telecom_submit()
        line.with_user(self.user_pm_mrs).action_telecom_validate()
        self.cost_2026.hourly_cost = 45.0  # le tarif change après la validation
        action = line.with_user(self.user_pm_mrs).action_telecom_correct()
        Line = self.env['account.analytic.line']
        new_line = Line.search(action['domain'])
        counter = Line.search([('telecom_correction_of_id', '=', line.id), ('telecom_is_counter_line', '=', True)])
        self.assertEqual((counter.unit_amount, counter.amount, counter.telecom_state), (-8.0, 240.0, 'validated'))
        self.assertEqual((new_line.unit_amount, new_line.telecom_state, new_line.telecom_correction_of_id),
                         (8.0, 'draft', line))
        self.assertEqual((line.unit_amount, line.amount, line.telecom_state), (8.0, -240.0, 'validated'))
        with self.assertRaises(UserError):
            line.with_user(self.user_pm_mrs).action_telecom_correct()
        new_line.write({'telecom_time_end': 16.0})
        self.affair.invalidate_recordset()
        self.assertEqual((self.affair.telecom_hours_validated, self.affair.telecom_hours_pending), (0.0, 7.0))
        self.assertEqual(self.affair.telecom_labor_cost, 0.0)

    def test_affair_figures_and_cost_center(self):
        for end in (17.0, 13.0):
            line = self.new_line(telecom_time_end=end)
            line.action_telecom_submit()
            line.with_user(self.user_pm_mrs).action_telecom_validate()
        self.new_line(date=date(2026, 6, 2))
        affair = self.affair.with_user(self.user_pm_mrs)
        self.assertEqual((affair.telecom_hours_validated, affair.telecom_hours_pending), (12.0, 8.0))
        self.assertEqual((affair.telecom_labor_cost, affair.telecom_labor_cost_pending), (360.0, 240.0))
        self.assertIn('8.0 h de pointage non validées', affair.telecom_margin_limits)
        self.assertNotIn('pointage,', affair.telecom_margin_limits)
        with self.assertRaises(AccessError):
            self.affair.with_user(self.user_tech_mrs).read(['telecom_labor_cost'])
        # Imputation automatique au centre de coûts de l'affaire (RG-07).
        column = self.env['telecom.cost.center']._get_analytic_plan()._column_name()
        self.assertEqual(self.affair[column], self.cc_mrs_fiber.analytic_account_id)
        self.assertEqual(line[column], self.cc_mrs_fiber.analytic_account_id)
        self.assertEqual(line.telecom_cost_center_id, self.cc_mrs_fiber)

    def test_visibility_and_cost_access(self):
        affair_lyo = self.create_affair('Affaire Lyon', agency=self.lyo)
        line_lyo = self.new_line(project_id=affair_lyo.id, task_id=False)
        line_mrs = self.new_line()
        Line = self.env['account.analytic.line']
        both = line_lyo | line_mrs
        self.assertEqual(Line.with_user(self.user_pm_mrs).search([('id', 'in', both.ids)]), line_mrs)
        self.assertEqual(Line.with_user(self.user_management).search([('id', 'in', both.ids)]), both)
        # Coûts horaires : contrôle de gestion et direction seulement.
        Cost = self.env['telecom.employee.cost']
        with self.assertRaises(AccessError):
            Cost.with_user(self.user_pm_mrs).search([])
        self.assertTrue(Cost.with_user(self.user_finance).search([]))
        with self.assertRaises(AccessError):
            line_mrs.with_user(self.user_pm_mrs).read(['telecom_hourly_cost'])

    def test_overtime_by_week(self):
        for day in range(1, 6):  # lundi 1er juin 2026 → vendredi : 5 × 8 h
            self.new_line(date=date(2026, 6, day))
        self.new_line(date=date(2026, 6, 8), telecom_time_end=12.0)
        self.env.flush_all()
        Week = self.env['telecom.timesheet.week']
        week = Week.search([('employee_id', '=', self.tech_employee.id), ('week_start', '=', date(2026, 6, 1))])
        self.assertEqual((week.hours, week.reference_hours, week.overtime_hours), (40.0, 35.0, 5.0))
        next_week = Week.search([('employee_id', '=', self.tech_employee.id), ('week_start', '=', date(2026, 6, 8))])
        self.assertEqual(next_week.overtime_hours, 0.0)
        self.env.company.telecom_weekly_hours = 39.0
        self.env.flush_all()
        Week.invalidate_model()
        self.assertEqual(Week.search([('id', '=', week.id)]).overtime_hours, 1.0)
