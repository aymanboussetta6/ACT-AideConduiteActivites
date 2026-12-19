from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged

from .common import TelecomProjectCase


@tagged('post_install', '-at_install', 'telecom')
class TestTelecomSaleOrder(TelecomProjectCase):

    def test_confirmation_requires_affair(self):
        affair = self.create_affair()
        with self.assertRaises(UserError):
            self.create_order(False).action_confirm()
        standard = self.env['project.project'].create({'name': 'Projet standard', 'allow_billable': True})
        with self.assertRaises(UserError):
            self.create_order(standard).action_confirm()
        with self.assertRaises(UserError):
            self.create_order(affair, partner=self.other_client).action_confirm()

        order = self.create_order(affair, qty=2)
        self.assertEqual(order.telecom_price_list_id, self.bpu)
        self.assertEqual(order.order_line.price_unit, 1000.0)
        order.action_confirm()
        self.assertEqual(order.state, 'sale')
        self.assertEqual(order.telecom_agency_id, self.mrs)
        with self.assertRaises(ValidationError):
            order.project_id = False

    def test_closed_affair_refuses_new_orders(self):
        affair = self.create_affair()
        confirmed = self.create_order(affair)
        confirmed.action_confirm()
        affair.action_telecom_start()
        affair.action_telecom_done()
        affair.action_telecom_close()
        with self.assertRaises(UserError):
            self.create_order(affair).action_confirm()
        # Les commandes déjà confirmées restent consultables et modifiables (hors règles d'affaire).
        confirmed.note = 'Commentaire après clôture'

    def test_affair_price_list_has_priority(self):
        special = self.env['telecom.price.list'].create({
            'name': 'BPU spécial', 'partner_id': self.client.id, 'contract_ref': 'SPECIAL',
            'date_start': self.bpu.date_start,
            'line_ids': [(0, 0, {'service_id': self.service.id, 'price_unit': 900.0})],
        })
        special.action_activate()
        affair = self.create_affair(telecom_price_list_id=special.id)
        order = self.create_order(affair)
        self.assertEqual(order.telecom_price_list_id, special)
        self.assertEqual(order.order_line.price_unit, 900.0)

    def test_client_order_ref_unique(self):
        affair = self.create_affair()
        first = self.create_order(affair, client_order_ref='CMD-0001')
        with self.assertRaises(ValidationError):
            self.create_order(affair, client_order_ref='CMD-0001', partner=self.client)
        # Même numéro chez un autre client : autorisé.
        self.create_order(False, client_order_ref='CMD-0001', partner=self.other_client)
        # Une commande annulée libère le numéro.
        first.action_cancel()
        self.create_order(affair, client_order_ref='CMD-0001')
