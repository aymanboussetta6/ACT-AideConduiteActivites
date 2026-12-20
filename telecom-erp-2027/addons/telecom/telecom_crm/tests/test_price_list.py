from datetime import date

from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged

from .common import TelecomCrmCase


@tagged('post_install', '-at_install', 'telecom')
class TestTelecomPriceList(TelecomCrmCase):

    def _new_bpu(self, **values):
        vals = {
            'name': 'BPU test',
            'partner_id': self.client.id,
            'operator_id': self.operator.id,
            'contract_ref': 'CT-001',
            'date_start': date(2028, 1, 1),
            'line_ids': [(0, 0, {'service_id': self.svc_study.id, 'price_unit': 500.0})],
        }
        vals.update(values)
        return self.env['telecom.price.list'].create(vals)

    def test_active_price_list_is_frozen(self):
        bpu = self.bpu
        self.assertEqual(bpu.state, 'active')
        line = bpu.line_ids[0]
        with self.assertRaises(UserError):
            line.price_unit = 999.0
        with self.assertRaises(UserError):
            line.unlink()
        with self.assertRaises(UserError):
            self.env['telecom.price.line'].create({'price_list_id': bpu.id, 'service_id': self.svc_study.id,
                                                   'price_unit': 1.0})
        with self.assertRaises(UserError):
            bpu.write({'partner_id': self.other_client.id})
        with self.assertRaises(UserError):
            bpu.write({'state': 'draft'})
        with self.assertRaises(UserError):
            bpu.unlink()
        bpu.write({'note': 'Remarque', 'date_end': date(2027, 12, 31)})
        self.assertEqual(bpu.date_end, date(2027, 12, 31))

    def test_activation_needs_prices(self):
        empty = self._new_bpu(line_ids=[])
        with self.assertRaises(UserError):
            empty.action_activate()
        empty.unlink()

    def test_no_overlap_between_active_price_lists(self):
        overlapping = self._new_bpu(date_start=date(2027, 6, 1))
        with self.assertRaises(ValidationError):
            overlapping.action_activate()
        other_contract = self._new_bpu(date_start=date(2027, 6, 1), contract_ref='CT-002')
        other_contract.action_activate()
        self.assertEqual(other_contract.state, 'active')

    def test_new_version_replaces_previous(self):
        action = self.bpu.action_new_version()
        v2 = self.env['telecom.price.list'].browse(action['res_id'])
        self.assertEqual((v2.state, v2.version, v2.previous_id, v2.name), ('draft', 2, self.bpu, self.bpu.name))
        self.assertEqual(len(v2.line_ids), 2)
        v2.write({'date_start': date(2027, 7, 1)})
        v2.line_ids.filtered(lambda line: line.service_id == self.svc_connection).price_unit = 160.0
        with self.assertRaises(UserError):
            self.bpu.action_new_version()  # une seule version suivante
        v2.action_activate()
        self.assertEqual(self.bpu.state, 'closed')
        self.assertEqual(self.bpu.date_end, date(2027, 6, 30))
        # L'ancienne version garde ses prix : l'historique n'est pas réécrit.
        old_line = self.bpu.line_ids.filtered(lambda line: line.service_id == self.svc_connection)
        self.assertEqual(old_line.price_unit, 150.0)
        logs = self.env['telecom.audit.log'].search([
            ('model', '=', 'telecom.price.list'), ('res_id', '=', self.bpu.id), ('operation', '=', 'state')],
            order='id')
        self.assertEqual(logs.mapped('new_value'), ['Actif', 'Clos'])

        PriceList = self.env['telecom.price.list']
        self.assertFalse(PriceList._find_active(self.client_contact, date(2027, 3, 1)))  # v1 close
        self.assertEqual(PriceList._find_active(self.client_contact, date(2027, 8, 1)), v2)
        self.assertFalse(PriceList._find_active(self.other_client, date(2027, 8, 1)))

    def test_find_active_ambiguous(self):
        self._new_bpu(date_start=date(2027, 1, 1), contract_ref='CT-002').action_activate()
        PriceList = self.env['telecom.price.list']
        self.assertFalse(PriceList._find_active(self.client, date(2027, 3, 1)))
        self.assertEqual(PriceList._find_active(self.client, date(2026, 12, 1)), PriceList)
