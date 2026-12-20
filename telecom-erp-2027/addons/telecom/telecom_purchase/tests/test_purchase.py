from odoo.addons.telecom_project.tests.common import TelecomProjectCase
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged


@tagged('post_install', '-at_install', 'telecom')
class TestTelecomPurchase(TelecomProjectCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Partner = cls.env['res.partner']
        cls.subcontractor = Partner.create({'name': 'Sous-traitant Fibre', 'is_company': True,
                                            'telecom_is_subcontractor': True})
        cls.supplier = Partner.create({'name': 'Grossiste Câbles', 'is_company': True})
        Product = cls.env['product.product']
        cls.prod_subcontracting = Product.create({'name': 'Raccordements sous-traités', 'type': 'service',
                                                  'purchase_ok': True})
        cls.prod_cable = Product.create({'name': 'Câble 144 FO', 'type': 'consu', 'purchase_ok': True})
        cls.affair = cls.create_affair('Affaire achats')
        cls.affair.action_telecom_start()
        cls.cc_column = cls.env['telecom.cost.center']._get_analytic_plan()._column_name()

    @classmethod
    def new_order(cls, partner=None, project=None, product=None, amount=1000.0, user=None, **values):
        vals = {
            'partner_id': (partner or cls.supplier).id,
            'project_id': project.id if project else False,
            'order_line': [(0, 0, {'product_id': (product or cls.prod_cable).id, 'product_qty': 1,
                                   'price_unit': amount, 'tax_ids': [(6, 0, [])]})],
        }
        vals.update(values)
        Order = cls.env['purchase.order']
        return (Order.with_user(user) if user else Order).create(vals)

    def distribution_accounts(self, line):
        return {int(a) for key in line.analytic_distribution or {} for a in key.split(',')}

    def test_affair_purchase_imputation(self):
        order = self.new_order(self.subcontractor, self.affair, self.prod_subcontracting, 30000.0)
        self.assertEqual((order.telecom_cost_nature, order.order_line.telecom_cost_nature),
                         ('subcontracting', 'subcontracting'))
        self.assertEqual((order.telecom_agency_id, order.telecom_cost_center_id), (self.mrs, self.cc_mrs_fiber))
        order.button_confirm()
        self.assertEqual(order.state, 'purchase')
        # Imputation automatique : affaire et centre de coûts de l'affaire (RG-07).
        self.assertIn(self.cc_mrs_fiber.analytic_account_id.id, self.distribution_accounts(order.order_line))
        self.assertEqual(self.affair[self.cc_column], self.cc_mrs_fiber.analytic_account_id)
        other = self.create_affair('Autre affaire')
        with self.assertRaises(UserError):
            order.project_id = other  # commande confirmée : affaire figée
        # La nature se précise par ligne.
        material = self.new_order(project=self.affair)
        self.assertEqual(material.telecom_cost_nature, 'purchases')
        material.order_line.telecom_cost_nature = 'equipment'
        self.assertEqual(material.order_line.telecom_cost_nature, 'equipment')

    def test_confirmation_rules(self):
        order = self.new_order()
        with self.assertRaises(UserError):
            order.button_confirm()  # ni affaire ni centre de coûts
        order.telecom_cost_center_id = self.cc_mrs_radio
        order.button_confirm()
        self.assertIn(self.cc_mrs_radio.analytic_account_id.id, self.distribution_accounts(order.order_line))
        with self.assertRaises(UserError):
            order.telecom_cost_center_id = self.cc_mrs_fiber
        closed = self.create_affair('Affaire clôturée')
        closed.action_telecom_start()
        closed.action_telecom_done()
        closed.action_telecom_close()
        with self.assertRaises(UserError):
            self.new_order(project=closed).button_confirm()

    def test_committed_costs_on_affair(self):
        """Coûts engagés de l'affaire : 30 000 € de sous-traitance + 10 000 € de matériel confirmés."""
        self.new_order(self.subcontractor, self.affair, self.prod_subcontracting, 30000.0).button_confirm()
        self.new_order(project=self.affair, amount=10000.0).button_confirm()
        self.new_order(project=self.affair, amount=5000.0)  # demande de prix non confirmée
        self.new_order(project=self.affair, amount=2000.0).button_cancel()
        affair = self.affair.with_user(self.user_pm_mrs)
        self.assertEqual(affair.telecom_purchase_committed, 40000.0)
        self.assertEqual(affair.telecom_subcontracting_committed, 30000.0)
        self.assertEqual(affair.telecom_purchase_count, 3)
        self.assertIn('1 demande(s) de prix non confirmée(s)', affair.telecom_margin_limits)
        self.assertNotIn('achats', affair.telecom_margin_limits)

    def test_visibility_and_access(self):
        affair_lyo = self.create_affair('Affaire Lyon', agency=self.lyo)
        order_lyo = self.new_order(project=affair_lyo)
        order_mrs = self.new_order(project=self.affair)
        overhead = self.new_order(telecom_cost_center_id=self.cc_lyo.id)
        Order = self.env['purchase.order']
        orders = order_lyo | order_mrs | overhead
        self.assertEqual(Order.with_user(self.user_pm_mrs).search([('id', 'in', orders.ids)]), order_mrs | overhead)
        self.assertEqual(Order.with_user(self.user_management).search([('id', 'in', orders.ids)]), orders)
        with self.assertRaises(AccessError):
            Order.with_user(self.user_tech_mrs).search([])
        with self.assertRaises(AccessError):
            self.affair.with_user(self.user_tech_mrs).read(['telecom_purchase_committed'])
        order = self.new_order(project=self.affair, user=self.user_pm_mrs)
        self.assertEqual(order.telecom_agency_id, self.mrs)
