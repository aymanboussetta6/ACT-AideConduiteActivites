from odoo.exceptions import ValidationError
from odoo.tests import tagged

from .common import TelecomAgencyCase


@tagged('post_install', '-at_install', 'telecom')
class TestTelecomUsersEmployees(TelecomAgencyCase):

    def test_default_agency_must_be_authorized(self):
        # Nice dépend de la Direction Sud, autorisée pour le directeur Sud.
        self.assertEqual(self.user_dir_sud.telecom_agency_id, self.nce)
        with self.assertRaises(ValidationError):
            self.user_tech_mrs.telecom_agency_id = self.lyo
        with self.assertRaises(ValidationError):
            self.user_dir_sud.telecom_agency_id = self.dir_sud

    def test_employee_assignment(self):
        employee = self.env['hr.employee'].create({'name': 'Karim Technicien', 'agency_id': self.nce.id})
        # Un seul centre de coûts à Nice : proposé automatiquement.
        self.assertEqual(employee.cost_center_id, self.cc_nce)
        self.assertEqual(employee.telecom_staff_category, 'employee')
        # Marseille a deux centres : l'ancien (Nice) ne convient plus et aucun n'est imposé.
        employee.agency_id = self.mrs
        self.assertFalse(employee.cost_center_id)
        employee.cost_center_id = self.cc_mrs_radio
        with self.assertRaises(ValidationError):
            employee.cost_center_id = self.cc_lyo
        self.assertEqual(self.mrs.employee_count, 1)

    def test_temporary_and_subcontractor_need_supplier(self):
        with self.assertRaises(ValidationError):
            self.env['hr.employee'].create({
                'name': 'Intérimaire', 'agency_id': self.mrs.id, 'telecom_staff_category': 'temporary'})
        supplier = self.env['res.partner'].create({'name': 'Intérim Services', 'is_company': True})
        employee = self.env['hr.employee'].create({
            'name': 'Intérimaire', 'agency_id': self.mrs.id, 'telecom_staff_category': 'temporary',
            'telecom_supplier_id': supplier.id})
        self.assertEqual(employee.telecom_supplier_id, supplier)

    def test_employees_readable_by_agency(self):
        """Les responsables choisissent les techniciens de leurs agences sans droits RH."""
        Employee = self.env['hr.employee']
        karim = Employee.create({'name': 'Karim Technicien', 'agency_id': self.mrs.id})
        lea = Employee.create({'name': 'Léa Technicienne', 'agency_id': self.lyo.id})
        found = Employee.with_user(self.user_tech_mrs).name_search('Techni')
        self.assertEqual([res[0] for res in found], [karim.id])
        self.assertEqual(karim.with_user(self.user_dir_sud).name, 'Karim Technicien')
        self.assertEqual(Employee.with_user(self.user_management).search([('id', 'in', (karim | lea).ids)]),
                         karim | lea)
