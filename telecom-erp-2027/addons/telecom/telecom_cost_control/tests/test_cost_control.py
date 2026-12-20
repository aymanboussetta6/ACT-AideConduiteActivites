from datetime import date, timedelta

from odoo import Command
from odoo.addons.telecom_billing.tests.common import TelecomBillingCase
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged


@tagged('post_install', '-at_install', 'telecom')
class TestTelecomCostControl(TelecomBillingCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Partner = cls.env['res.partner']
        cls.subcontractor = Partner.create({'name': 'Sous-traitant Radio', 'is_company': True,
                                            'telecom_is_subcontractor': True})
        cls.supplier = Partner.create({'name': 'Grossiste Matériel', 'is_company': True})
        Product = cls.env['product.product']
        cls.prod_subcontracting = Product.create({'name': 'Installation sous-traitée', 'type': 'service',
                                                  'purchase_ok': True})
        cls.prod_material = Product.create({'name': 'Antennes et câbles', 'type': 'consu', 'purchase_ok': True})
        cls.activity = cls.env['telecom.activity'].create({'name': 'Travaux radio', 'code': 'T-RAD'})
        cls.env['telecom.employee.cost'].create({
            'employee_id': cls.tech_employee.id, 'hourly_cost': 50.0, 'date_start': date(2027, 1, 1)})

    def purchase(self, affair, partner, product, amount):
        order = self.env['purchase.order'].create({
            'partner_id': partner.id, 'project_id': affair.id if affair else False,
            'order_line': [Command.create({'product_id': product.id, 'product_qty': 1, 'price_unit': amount,
                                           'tax_ids': [Command.set([])]})],
        })
        return order

    def hours(self, affair, weeks=10, hours=40.0):
        Line = self.env['account.analytic.line']
        lines = Line.create([{
            'project_id': affair.id, 'employee_id': self.tech_employee.id, 'name': 'Installation',
            'date': date(2027, 3, 1) + timedelta(weeks=week), 'unit_amount': hours,
            'telecom_activity_id': self.activity.id,
        } for week in range(weeks)])
        lines.with_user(self.user_pm_mrs).action_telecom_submit()
        lines.with_user(self.user_pm_mrs).action_telecom_validate()
        return lines

    def scenario(self):
        """Affaire fictive NGT-2027-0001 du cahier des charges, alimentée par les seules pièces d'origine."""
        affair = self.create_affair('Déploiement mobile (scénario)')
        order = self.create_order(affair, qty=100)
        order.action_confirm()
        Budget = self.env['telecom.project.budget.line']
        Budget.create({'project_id': affair.id, 'nature': 'labor', 'initial_amount': 45000.0})
        Budget.create({'project_id': affair.id, 'nature': 'subcontracting', 'initial_amount': 30000.0})
        affair.action_telecom_start()
        # Production acceptée : 80 000 € (50 + 20 facturées, 10 acceptées depuis longtemps et non facturées).
        prod_50 = self.billable(50.0, order=order, project_id=affair.id, task_id=False)
        prod_20 = self.billable(20.0, order=order, project_id=affair.id, task_id=False)
        self.billable(10.0, order=order, project_id=affair.id, task_id=False, date=date(2026, 9, 1))
        self.invoice(prod_50 | prod_20)  # facturé : 70 000 €
        # Coûts engagés : 60 000 € = 20 000 € de main-d'œuvre + 30 000 € de sous-traitance + 10 000 € de matériel.
        self.hours(affair)
        self.purchase(affair, self.subcontractor, self.prod_subcontracting, 30000.0).button_confirm()
        self.purchase(affair, self.supplier, self.prod_material, 10000.0).button_confirm()
        self.purchase(affair, self.supplier, self.prod_material, 99999.0)  # demande de prix : non comptée
        return affair

    def test_financial_scenario_ngt_2027_0001(self):
        affair = self.scenario()
        figures = self.env['telecom.margin.engine']._compute(affair)[affair.id]
        self.assertEqual(figures['ordered'], 100000.0)
        self.assertEqual(figures['budget_initial'], 75000.0)
        self.assertEqual(figures['accepted'], 80000.0)
        self.assertEqual(figures['invoiced'], 70000.0)
        self.assertEqual(figures['cost_committed'], 60000.0)
        self.assertEqual(figures['cost_labor'], 20000.0)
        self.assertEqual(figures['cost_subcontracting'], 30000.0)
        self.assertEqual(figures['cost_purchases'], 10000.0)
        # Résultats attendus du cahier des charges.
        self.assertEqual(figures['margin_initial'], 25000.0, 'marge prévisionnelle initiale')
        self.assertEqual(figures['margin_accepted'], 20000.0, 'marge sur production acceptée / sur coût réel engagé')
        self.assertEqual(figures['to_invoice'], 10000.0, 'production acceptée non facturée')
        self.assertAlmostEqual(figures['margin_accepted_rate'], 25.0)
        self.assertEqual(figures['remaining_to_invoice'], 30000.0)
        self.assertEqual(figures['budget_gap'], 15000.0)
        self.assertTrue(figures['alert_unbilled'])
        self.assertTrue(figures['alert_billing_delay'], 'production acceptée le 01/09/2026, toujours non facturée')
        self.assertFalse(figures['alert_budget_overrun'] or figures['alert_negative_margin'])
        self.assertFalse(figures['alert_excessive_hours'])
        self.assertIn('demande(s) de prix non confirmée(s)', figures['limits'])
        self.assertNotIn('non encore intégrées', figures['limits'])
        self.assertNotIn('aucun coût enregistré', figures['limits'])
        # Les mêmes règles alimentent l'affaire.
        pm_affair = affair.with_user(self.user_pm_mrs)
        self.assertEqual(pm_affair.telecom_margin_accepted, 20000.0)
        self.assertEqual(pm_affair.telecom_cost_committed, 60000.0)
        self.assertIn('Retard de facturation', pm_affair.telecom_alerts)

    def test_actual_costs_and_unassigned(self):
        affair = self.scenario()
        order = self.env['purchase.order'].search([('project_id', '=', affair.id), ('partner_id', '=',
                                                                                     self.subcontractor.id)])
        bill = self.env['account.move'].create({
            'move_type': 'in_invoice', 'partner_id': self.subcontractor.id, 'invoice_date': date(2027, 5, 31),
            'invoice_line_ids': [Command.create({
                'product_id': self.prod_subcontracting.id, 'quantity': 1, 'price_unit': 25000.0,
                'purchase_line_id': order.order_line.id, 'tax_ids': [Command.set([])]})],
        })
        bill.action_post()
        self.assertEqual(bill.telecom_project_id, affair)
        figures = self.env['telecom.margin.engine']._compute(affair)[affair.id]
        self.assertEqual(figures['cost_actual'], 45000.0, "20 000 € de main-d'œuvre + 25 000 € facturés")
        self.assertEqual(figures['margin_actual'], 25000.0, 'facturé 70 000 - coûts réels 45 000')
        entry = self.env['telecom.cost.entry'].search([('move_id', '=', bill.id)])
        self.assertEqual((entry.nature, entry.amount, entry.is_actual), ('subcontracting', 25000.0, True))

        Engine = self.env['telecom.margin.engine']
        before = Engine._unassigned_costs()
        stray = self.env['account.move'].create({
            'move_type': 'in_invoice', 'partner_id': self.supplier.id, 'invoice_date': date(2027, 5, 31),
            'invoice_line_ids': [Command.create({'name': 'Location nacelle', 'quantity': 1, 'price_unit': 800.0,
                                                 'tax_ids': [Command.set([])]})],
        })
        stray.action_post()
        self.assertEqual(Engine._unassigned_costs() - before, 800.0, 'coût sans affaire ni centre de coûts')

    def test_alerts(self):
        affair = self.scenario()
        self.purchase(affair, self.supplier, self.prod_material, 50000.0).button_confirm()
        self.hours(affair, weeks=1, hours=50.0)
        figures = self.env['telecom.margin.engine']._compute(affair)[affair.id]
        self.assertTrue(figures['alert_budget_overrun'], '112 500 € engagés pour 75 000 € de budget')
        self.assertTrue(figures['alert_negative_margin'])
        self.assertTrue(figures['alert_excessive_hours'], '90 h la semaine du 01/03/2027')

    def test_margin_without_costs_shows_its_limit(self):
        """Règle absolue 7 : production acceptée sans aucun coût -> marge à 100 % signalée comme surestimée."""
        self.billable(5.0)
        figures = self.env['telecom.margin.engine']._compute(self.affair)[self.affair.id]
        self.assertTrue(figures['accepted'])
        self.assertEqual(figures['margin_accepted'], figures['accepted'])
        self.assertIn('aucun coût enregistré', figures['limits'])

    def test_snapshot_history(self):
        affair = self.scenario()
        first = self.env['telecom.margin.snapshot']._take(affair)
        self.assertEqual((first.margin_initial, first.margin_accepted, first.to_invoice), (25000.0, 20000.0, 10000.0))
        self.assertTrue(first.is_latest and first.has_alert)
        self.assertEqual(first.agency_id, self.mrs)
        with self.assertRaises(UserError):
            first.write({'margin_accepted': 0.0})
        with self.assertRaises(UserError):
            first.unlink()
        self.purchase(affair, self.supplier, self.prod_material, 5000.0).button_confirm()
        affair.with_user(self.user_finance).action_telecom_take_snapshot()
        second = self.env['telecom.margin.snapshot'].search([('project_id', '=', affair.id), ('is_latest', '=', True)])
        self.assertEqual(second.margin_accepted, 15000.0)
        self.assertFalse(first.is_latest)
        self.assertEqual(first.margin_accepted, 20000.0, "l'historique n'est jamais recalculé")
        self.env['telecom.margin.snapshot']._cron_take()

    def test_access(self):
        affair = self.scenario()
        self.env['telecom.margin.snapshot']._take(affair)
        Snapshot = self.env['telecom.margin.snapshot']
        self.assertEqual(Snapshot.with_user(self.user_pm_mrs).search([('project_id', '=', affair.id)]).project_id,
                         affair)
        lyon_pm = self.user_pm_mrs.copy({'login': 'ra_lyo'})
        lyon_pm.write({'telecom_agency_ids': [(6, 0, self.lyo.ids)], 'telecom_agency_id': self.lyo.id})
        self.assertFalse(Snapshot.with_user(lyon_pm).search([('project_id', '=', affair.id)]))
        with self.assertRaises(AccessError):
            self.env['telecom.cost.entry'].with_user(self.user_pm_mrs).search([])  # coûts horaires indirects
        self.assertTrue(self.env['telecom.cost.entry'].with_user(self.user_finance).search(
            [('project_id', '=', affair.id)]))
        with self.assertRaises(AccessError):
            affair.with_user(self.user_tech_mrs).read(['telecom_margin_accepted'])
