from odoo.exceptions import AccessError
from odoo.tests import tagged

from .common import TelecomProjectCase


@tagged('post_install', '-at_install', 'telecom')
class TestTelecomProjectVisibility(TelecomProjectCase):
    """RG-22 / RG-23 appliquées aux modèles natifs (projets, tâches, commandes) et aux sites."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.affair_mrs = cls.create_affair('Affaire Marseille')
        cls.affair_nce = cls.create_affair('Affaire Nice', agency=cls.nce)
        cls.affair_lyo = cls.create_affair('Affaire Lyon', agency=cls.lyo)
        cls.standard = cls.env['project.project'].create({'name': 'Projet standard'})
        cls.affairs = cls.affair_mrs | cls.affair_nce | cls.affair_lyo | cls.standard
        Task = cls.env['project.task']
        cls.tasks = Task.create([
            {'name': f'Intervention {affair.name}', 'project_id': affair.id,
             'telecom_technician_id': cls.tech_employee.id}
            for affair in cls.affair_mrs | cls.affair_nce | cls.affair_lyo
        ]) | Task.create({'name': 'Tâche standard', 'project_id': cls.standard.id})
        Site = cls.env['telecom.project.site']
        cls.sites = Site.create([
            {'name': f'Site {affair.name}', 'code': 'S1', 'project_id': affair.id}
            for affair in cls.affair_mrs | cls.affair_nce | cls.affair_lyo
        ])
        cls.orders = cls.create_order(cls.affair_mrs) | cls.create_order(cls.affair_lyo)

    def visible(self, user, records):
        return records.with_user(user).search([('id', 'in', records.ids)])

    def test_projects_by_agency(self):
        self.assertEqual(self.visible(self.user_tech_mrs, self.affairs), self.affair_mrs | self.standard)
        self.assertEqual(self.visible(self.user_dir_sud, self.affairs),
                         self.affair_mrs | self.affair_nce | self.standard)
        self.assertEqual(self.visible(self.user_management, self.affairs), self.affairs)
        self.assertEqual(self.visible(self.user_no_agency, self.affairs), self.standard)
        with self.assertRaises(AccessError):
            self.affair_lyo.with_user(self.user_tech_mrs).read(['name'])

    def test_tasks_sites_orders_by_agency(self):
        self.assertEqual(self.visible(self.user_tech_mrs, self.tasks).mapped('project_id'),
                         self.affair_mrs | self.standard)
        self.assertEqual(self.visible(self.user_dir_sud, self.tasks).mapped('project_id'),
                         self.affair_mrs | self.affair_nce | self.standard)
        self.assertEqual(self.visible(self.user_tech_mrs, self.sites).project_id, self.affair_mrs)
        self.assertEqual(self.visible(self.user_management, self.sites), self.sites)
        self.assertEqual(self.visible(self.user_pm_mrs, self.orders).project_id, self.affair_mrs)
        self.assertEqual(self.visible(self.user_dir_sud, self.orders).project_id, self.affair_mrs)

    def test_cannot_create_or_move_outside_agencies(self):
        Project = self.env['project.project'].with_user(self.user_pm_mrs)
        affair = Project.create({'name': 'Affaire du RA', 'telecom_affair_type': 'client',
                                 'partner_id': self.client.id, 'cost_center_id': self.cc_mrs_fiber.id})
        self.assertEqual(affair.agency_id, self.mrs)
        with self.assertRaises(AccessError):
            Project.create({'name': 'Affaire Lyon interdite', 'telecom_affair_type': 'client',
                            'partner_id': self.client.id, 'agency_id': self.lyo.id})
        with self.assertRaises(AccessError):
            affair.write({'agency_id': self.lyo.id, 'cost_center_id': self.cc_lyo.id})
        with self.assertRaises(AccessError):
            self.env['telecom.project.site'].with_user(self.user_pm_mrs).create({
                'name': 'Site Lyon', 'code': 'X', 'project_id': self.affair_lyo.id})

    def test_financial_data_is_restricted(self):
        affair = self.affair_mrs.with_user(self.user_tech_mrs)
        self.assertEqual(affair.name, 'Affaire Marseille')
        with self.assertRaises(AccessError):
            affair.read(['telecom_ordered_amount'])
        with self.assertRaises(AccessError):
            self.env['telecom.project.budget.line'].with_user(self.user_tech_mrs).search([])
        pm_affair = self.affair_mrs.with_user(self.user_pm_mrs)
        self.assertEqual(pm_affair.telecom_ordered_amount, 0.0)

    def test_new_agency_immediately_visible_to_management(self):
        self.assertTrue(self.visible(self.user_management, self.affairs))
        tls = self.env['telecom.agency'].create({'name': 'Toulouse', 'code': 'TLS', 'parent_id': self.dir_sud.id})
        self.env['telecom.cost.center'].create({'name': 'Toulouse', 'code': 'TLS-01', 'agency_id': tls.id})
        affair_tls = self.create_affair('Affaire Toulouse', agency=tls)
        self.assertEqual(self.visible(self.user_management, affair_tls), affair_tls)
        self.assertEqual(self.visible(self.user_dir_sud, affair_tls), affair_tls)
        self.assertFalse(self.visible(self.user_tech_mrs, affair_tls))
