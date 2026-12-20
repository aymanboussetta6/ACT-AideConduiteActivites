from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import TelecomBillingCase


@tagged('post_install', '-at_install', 'telecom')
class TestTelecomBilling(TelecomBillingCase):

    def test_invoice_billable_production(self):
        prod_a, prod_b = self.billable(10.0), self.billable(5.0)
        invoice = self.invoice(prod_a | prod_b, post=False)
        self.assertEqual(len(invoice), 1, 'une facture par commande client')
        self.assertEqual(invoice.telecom_project_id, self.affair)
        self.assertEqual(invoice.telecom_agency_id, self.mrs)
        self.assertEqual(invoice.amount_untaxed, 15000.0)
        lines = invoice.invoice_line_ids
        self.assertEqual(lines.sale_line_ids, self.order.order_line, 'rapprochement avec la commande')
        self.assertIn(str(self.affair.cost_center_id.analytic_account_id.id), ','.join(lines[0].analytic_distribution),
                      'imputation au centre de coûts de l’affaire')
        self.assertTrue(prod_a.is_being_invoiced)
        self.assertEqual(prod_a.state, 'billable', 'facturée seulement à la validation de la facture')
        invoice.action_post()
        self.assertEqual((prod_a | prod_b).mapped('state'), ['invoiced', 'invoiced'])
        self.assertEqual(self.order.order_line.qty_invoiced, 15.0)
        self.assertEqual(self.affair.telecom_invoiced, 15000.0)
        self.assertEqual(self.affair.telecom_production_invoiced, 15000.0)
        self.assertNotIn('facturation', self.affair.telecom_margin_limits)

    def test_no_double_billing(self):
        production = self.billable(10.0)
        invoice = self.invoice(production, post=False)
        with self.assertRaises(UserError):
            self.invoice(production)  # déjà sur une facture en brouillon
        with self.assertRaises(UserError):
            invoice.invoice_line_ids[0].quantity = 12.0
        invoice.unlink()  # brouillon supprimé : la production redevient facturable
        self.assertFalse(production.is_being_invoiced)
        invoice = self.invoice(production)
        self.assertEqual(production.state, 'invoiced')
        with self.assertRaises(UserError):
            self.invoice(production)  # déjà facturée
        with self.assertRaises(UserError):
            invoice.button_draft()  # correction par avoir uniquement
        accepted = self.accept(self.new_production(qty=3.0, order_id=self.order.id))
        with self.assertRaises(UserError):
            self.invoice(accepted)  # acceptée mais pas rendue facturable

    def test_no_invoice_outside_production(self):
        """RG-08 : une prestation d'affaire ne se facture pas directement depuis la commande."""
        self.billable(10.0)
        direct = self.env['account.move'].create({
            'move_type': 'out_invoice', 'partner_id': self.client.id,
            'invoice_line_ids': [Command.create({
                'product_id': self.product.id, 'quantity': 10, 'price_unit': 1000.0,
                'sale_line_ids': [Command.set(self.order.order_line.ids)]})],
        })
        self.assertEqual(direct.telecom_project_id, self.affair)
        with self.assertRaises(UserError):
            direct.action_post()
        other = self.env['account.move'].create({
            'move_type': 'out_invoice', 'partner_id': self.other_client.id,
            'invoice_line_ids': [Command.create({'name': 'Prestation hors affaire', 'quantity': 1,
                                                 'price_unit': 100.0})],
        })
        other.action_post()  # facture hors affaire : fonctionnement standard
        self.assertFalse(other.telecom_project_id)

    def test_credit_note(self):
        production = self.billable(10.0)
        invoice = self.invoice(production)
        wizard = self.env['account.move.reversal'].with_context(
            active_model='account.move', active_ids=invoice.ids).create({'journal_id': invoice.journal_id.id})
        refund = self.env['account.move'].browse(wizard.refund_moves()['res_id'])
        self.assertEqual(refund.telecom_project_id, self.affair)
        refund.action_post()
        self.assertEqual(self.affair.telecom_invoiced, 0.0, 'facturé net des avoirs')
        self.assertEqual(production.state, 'invoiced', "l'avoir ne rend pas la production refacturable")

    def test_access(self):
        production = self.billable(10.0)
        with self.assertRaises(AccessError):
            self.invoice(production, user=self.user_pm_mrs)
        invoice = self.invoice(production)
        lyon_finance = self.user_finance.copy({'login': 'cdg_lyo'})
        lyon_finance.write({'telecom_agency_ids': [(6, 0, self.lyo.ids)], 'telecom_agency_id': self.lyo.id})
        self.assertFalse(self.env['account.move'].with_user(lyon_finance).search([('id', '=', invoice.id)]))
        self.assertEqual(self.env['account.move'].with_user(self.user_finance).search([('id', '=', invoice.id)]),
                         invoice)
