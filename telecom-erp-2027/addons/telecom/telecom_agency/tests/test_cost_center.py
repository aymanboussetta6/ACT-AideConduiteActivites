from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged

from .common import TelecomAgencyCase


@tagged('post_install', '-at_install', 'telecom')
class TestTelecomCostCenter(TelecomAgencyCase):

    def test_analytic_account_created_in_plan(self):
        account = self.cc_mrs_fiber.analytic_account_id
        self.assertTrue(account)
        self.assertEqual(account.plan_id, self.env.ref('telecom_agency.analytic_plan_cost_centers'))
        self.assertEqual((account.name, account.code), ('Fibre Marseille', 'MRS-FIB'))
        self.assertEqual(self.cc_mrs_fiber.display_name, '[MRS-FIB] Fibre Marseille')

    def test_analytic_account_kept_in_sync(self):
        self.cc_mrs_fiber.write({'name': 'FTTH Marseille', 'code': 'mrs-ftth'})
        account = self.cc_mrs_fiber.analytic_account_id
        self.assertEqual((account.name, account.code), ('FTTH Marseille', 'MRS-FTTH'))
        self.cc_mrs_fiber.active = False
        self.assertFalse(account.active)

    def test_cost_center_belongs_to_an_agency_not_a_direction(self):
        with self.assertRaises(ValidationError):
            self.env['telecom.cost.center'].create({'name': 'Siège', 'code': 'DSUD-01', 'agency_id': self.dir_sud.id})

    def test_analytic_account_must_be_in_cost_center_plan(self):
        other_plan = self.env['account.analytic.plan'].create({'name': 'Projets'})
        foreign = self.env['account.analytic.account'].create({'name': 'Autre', 'plan_id': other_plan.id})
        with self.assertRaises(ValidationError):
            self.env['telecom.cost.center'].create({
                'name': 'Mauvais plan', 'code': 'BAD', 'agency_id': self.mrs.id, 'analytic_account_id': foreign.id})

    def test_unlink_removes_unused_analytic_account(self):
        center = self.env['telecom.cost.center'].create({'name': 'Temporaire', 'code': 'TMP', 'agency_id': self.lyo.id})
        account = center.analytic_account_id
        center.unlink()
        self.assertFalse(account.exists())

    def test_unlink_refused_when_analytic_lines_exist(self):
        plan_field = self.cc_lyo.analytic_account_id.plan_id._column_name()
        self.env['account.analytic.line'].create({
            'name': 'Imputation', 'amount': -100, plan_field: self.cc_lyo.analytic_account_id.id})
        with self.assertRaises(UserError):
            self.cc_lyo.unlink()
        self.assertTrue(self.cc_lyo.exists())
