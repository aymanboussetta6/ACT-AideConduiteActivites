from odoo.exceptions import AccessError
from odoo.tests import tagged

from .common import TelecomProductionCase


@tagged('post_install', '-at_install', 'telecom')
class TestTelecomProductionAccess(TelecomProductionCase):

    def test_visibility_by_agency(self):
        affair_lyo = self.create_affair('Affaire Lyon', agency=self.lyo)
        affair_lyo.action_telecom_start()
        prod_mrs = self.new_production()
        prod_lyo = self.new_production(project_id=affair_lyo.id, task_id=False)
        both = prod_mrs | prod_lyo
        Production = self.env['telecom.production']
        self.assertEqual(Production.with_user(self.user_tech_mrs).search([('id', 'in', both.ids)]), prod_mrs)
        self.assertEqual(Production.with_user(self.user_management).search([('id', 'in', both.ids)]), both)
        with self.assertRaises(AccessError):
            self.new_production(project_id=affair_lyo.id, task_id=False, user=self.user_tech_mrs)

    def test_technician_sees_quantities_not_prices(self):
        production = self.new_production(user=self.user_tech_mrs)
        as_tech = production.with_user(self.user_tech_mrs)
        self.assertEqual(as_tech.line_ids.qty_declared, 10)
        names = sorted(as_tech.technician_ids.employee_id.mapped('name'))
        self.assertEqual(names, ['Technicien Deux', 'Technicien Un'])
        with self.assertRaises(AccessError):
            as_tech.read(['amount_declared'])
        with self.assertRaises(AccessError):
            as_tech.line_ids.read(['price_unit'])
        self.assertEqual(production.with_user(self.user_pm_mrs).amount_declared, 10000.0)

    def test_only_managers_validate(self):
        production = self.new_production()
        production.action_declare()
        as_tech = production.with_user(self.user_tech_mrs)
        with self.assertRaises(AccessError):
            as_tech.action_start_review()
        production.with_user(self.user_pm_mrs).action_start_review()
        with self.assertRaises(AccessError):
            as_tech.action_validate()
        with self.assertRaises(AccessError):
            as_tech._telecom_reject('internal', self.reason, 'Non')
