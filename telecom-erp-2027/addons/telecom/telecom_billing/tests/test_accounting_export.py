from datetime import date

from psycopg2 import IntegrityError

from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tools import mute_logger

from .common import TelecomBillingCase


@tagged('post_install', '-at_install', 'telecom')
class TestTelecomAccountingExport(TelecomBillingCase):

    def new_export(self):
        Export = self.env['telecom.accounting.export'].with_user(self.user_finance)
        export = Export.create({'date_to': date(2027, 12, 31)})
        export.action_load_moves()
        return export

    def test_export_reconcile_and_no_double_export(self):
        invoice = self.invoice(self.billable(10.0))
        self.assertEqual(invoice.telecom_export_state, 'to_export')
        export = self.new_export()
        self.assertEqual(export.line_ids.move_id, invoice)
        self.assertEqual(invoice.telecom_export_state, 'in_batch')
        self.assertRegex(export.reference, r'^EXPC-\d{4}-\d{4}$')
        self.assertFalse(self.new_export().line_ids, 'une pièce dans un lot ne se recharge pas ailleurs')
        other = self.env['telecom.accounting.export'].create({})
        with self.assertRaises(IntegrityError), mute_logger('odoo.sql_db'), self.env.cr.savepoint():
            self.env['telecom.accounting.export.line'].create({'export_id': other.id, 'move_id': invoice.id})

        export.action_generate()
        content = export.file.content.decode()
        rows = [row.split('|') for row in content.strip().split('\r\n')]
        self.assertEqual(rows[0][:3], ['JournalCode', 'JournalLib', 'EcritureNum'])
        self.assertEqual(len(rows[0]), 18)
        self.assertTrue(all(row[2] == invoice.name for row in rows[1:]))
        debit = sum(float(row[11].replace(',', '.')) for row in rows[1:])
        credit = sum(float(row[12].replace(',', '.')) for row in rows[1:])
        self.assertAlmostEqual(debit, credit)
        self.assertAlmostEqual(debit, export.total_debit)
        with self.assertRaises(UserError):
            invoice.button_draft()

        export.write({'reported_move_count': 1, 'reported_total': export.total_debit - 1})
        with self.assertRaises(UserError):
            export.action_done()  # rapprochement en écart
        export.write({'reported_total': export.total_debit})
        export.action_done()
        self.assertEqual(export.state, 'done')
        self.assertEqual(invoice.telecom_export_state, 'exported')
        self.assertFalse(self.new_export().line_ids, 'une pièce exportée ne repart pas')

    def test_rejection_and_cancel(self):
        invoice = self.invoice(self.billable(10.0))
        export = self.new_export()
        export.action_generate()
        wizard = self.env['telecom.accounting.reject.wizard'].create({
            'line_ids': [(6, 0, export.line_ids.ids)], 'reason': 'Compte client inconnu'})
        wizard.action_reject()
        self.assertEqual(invoice.telecom_export_state, 'rejected')
        self.assertEqual(export.move_count, 0)
        retry = self.new_export()
        self.assertEqual(retry.line_ids.move_id, invoice, 'pièce rejetée : de nouveau exportable')
        retry.action_cancel()
        self.assertEqual(invoice.telecom_export_state, 'rejected')
        self.assertEqual(self.new_export().line_ids.move_id, invoice)
