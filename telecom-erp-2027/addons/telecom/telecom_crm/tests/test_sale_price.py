from datetime import datetime

from odoo.tests import tagged

from .common import TelecomCrmCase


@tagged('post_install', '-at_install', 'telecom')
class TestTelecomSalePrice(TelecomCrmCase):

    def _order(self, partner, lines):
        return self.env['sale.order'].create({
            'partner_id': partner.id,
            'date_order': datetime(2027, 3, 1, 10, 0),
            'order_line': [(0, 0, {'product_id': product.id, 'product_uom_qty': qty}) for product, qty in lines],
        })

    def test_order_prices_come_from_price_list(self):
        self.svc_study.product_id.list_price = 800.0
        order = self._order(self.client_contact, [
            (self.svc_connection.product_id, 10),
            (self.svc_cable.product_id, 1000),
            (self.svc_study.product_id, 1),
        ])
        self.assertEqual(order.telecom_price_list_id, self.bpu)
        prices = {line.product_id: line.price_unit for line in order.order_line}
        self.assertEqual(prices[self.svc_connection.product_id], 150.0)
        self.assertEqual(prices[self.svc_cable.product_id], 2.5)
        # Prestation absente du BPU : prix de l'article (liste de prix Odoo).
        self.assertEqual(prices[self.svc_study.product_id], 800.0)
        self.assertEqual(order.amount_untaxed, 1500.0 + 2500.0 + 800.0)
        line = order.order_line.filtered(lambda line: line.product_id == self.svc_connection.product_id)
        self.assertEqual(line.telecom_price_line_id.external_code, 'A01')

    def test_no_price_list_for_other_client(self):
        self.svc_connection.product_id.list_price = 99.0
        order = self._order(self.other_client, [(self.svc_connection.product_id, 1)])
        self.assertFalse(order.telecom_price_list_id)
        self.assertEqual(order.order_line.price_unit, 99.0)

    def test_changing_price_list_updates_draft_prices(self):
        order = self._order(self.client, [(self.svc_connection.product_id, 2)])
        self.assertEqual(order.order_line.price_unit, 150.0)
        special = self.env['telecom.price.list'].create({
            'name': 'BPU chantier spécial',
            'partner_id': self.client.id,
            'contract_ref': 'SPECIAL',
            'date_start': self.bpu.date_start,
            'line_ids': [(0, 0, {'service_id': self.svc_connection.id, 'price_unit': 140.0})],
        })
        special.action_activate()
        order.telecom_price_list_id = special
        self.assertEqual(order.order_line.price_unit, 140.0)
