"""Recette (phase 8) : les 14 critères du cahier des charges (§ 6), joués de bout en bout avec les profils réels.

Chaque étape porte le numéro du critère. Les données sont fictives. La sauvegarde / restauration (critère 14) se
vérifie avec les scripts d'exploitation (voir docs/recette/RECETTE.md), pas dans un test unitaire.
"""
import base64
from datetime import date

from odoo import Command
from odoo.addons.telecom_billing.tests.common import TelecomBillingCase
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import new_test_user, tagged


@tagged('post_install', '-at_install', 'telecom', 'telecom_acceptance')
class TestTelecomAcceptance(TelecomBillingCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.tech_employee.user_id = cls.user_tech_mrs
        cls.user_tech_lyo = new_test_user(
            cls.env, login='tech_lyo', name='Technicien Lyon', groups='telecom_core.group_telecom_user',
            telecom_agency_ids=[(6, 0, cls.lyo.ids)], telecom_agency_id=cls.lyo.id)
        cls.activity = cls.env['telecom.activity'].create({'name': 'Raccordement fibre', 'code': 'T-RACC'})
        cls.env['telecom.employee.cost'].create({
            'employee_id': cls.tech_employee.id, 'hourly_cost': 40.0, 'date_start': date(2026, 1, 1)})
        Service = cls.env['telecom.service']
        cls.svc_pm = Service.create({'code': 'FO-PM', 'name': 'Pose point de mutualisation'})
        cls.svc_racc = Service.create({'code': 'FO-RACC', 'name': 'Raccordement abonné'})
        cls.subcontractor = cls.env['res.partner'].create({
            'name': 'Sous-traitant fictif', 'is_company': True, 'telecom_is_subcontractor': True})
        cls.prod_subcontracting = cls.env['product.product'].create({
            'name': 'Tirage sous-traité', 'type': 'service', 'purchase_ok': True})

    # ------------------------------------------------------------------ outils
    def bpu_connector(self):
        """Connecteur fictif de reprise des BPU (pas un format FMAPP / COS / ACT)."""
        def field(name):
            return self.env['ir.model.fields']._get('telecom.price.line', name).id
        sample = self.env['ir.attachment'].create({'name': 'bpu_fictif.csv', 'raw': b'BPU;Code;Prix\n'})
        connector = self.env['telecom.connector'].create({
            'name': 'Reprise BPU (fictif)', 'code': 'BPU-DEMO', 'system': 'other',
            'target_model_id': self.env['ir.model']._get_id('telecom.price.line'),
            'key_columns': 'BPU, Code', 'sample_attachment_ids': [Command.set(sample.ids)],
            'mapping_ids': [
                Command.create({'source_column': 'BPU', 'target_field_id': field('price_list_id'), 'required': True,
                                'lookup_field': 'name', 'lookup_domain': "[('state', '=', 'draft')]"}),
                Command.create({'source_column': 'Code', 'target_field_id': field('service_id'), 'required': True,
                                'transform': 'upper', 'lookup_field': 'code'}),
                Command.create({'source_column': 'Code client', 'target_field_id': field('external_code')}),
                Command.create({'source_column': 'Prix', 'target_field_id': field('price_unit'), 'required': True}),
            ],
        })
        connector.action_start_mapping()
        connector.action_validate()
        return connector

    def import_file(self, connector, rows, user):
        content = '\r\n'.join(['BPU;Code;Code client;Prix'] + [';'.join(row) for row in rows]).encode('cp1252')
        batch = self.env['telecom.import.batch'].with_user(user).create({
            'connector_id': connector.id, 'file': base64.b64encode(content).decode(), 'file_name': 'bpu.csv'})
        batch.action_preview()
        return batch

    def audit(self, record, operation='state'):
        return self.env['telecom.audit.log'].search([
            ('model', '=', record._name), ('res_id', 'in', record.ids), ('operation', '=', operation)])

    # ------------------------------------------------------------------ chaîne complète
    def test_end_to_end_chain(self):
        pm, tech, finance, director = self.user_pm_mrs, self.user_tech_mrs, self.user_finance, self.user_dir_sud

        # 4. Import BPU : tarifs correctement intégrés (nouvelle version du BPU, contrôlée avant intégration).
        new_bpu = self.env['telecom.price.list'].browse(self.bpu.with_user(director).action_new_version()['res_id'])
        connector = self.bpu_connector()
        self.assertEqual((new_bpu.name, new_bpu.version, new_bpu.state), (self.bpu.name, 2, 'draft'))
        bad = self.import_file(connector, [[self.bpu.name, 'fo-pm', 'A10', '250,00'],
                                           [self.bpu.name, 'INCONNU', 'A99', '12']], director)
        self.assertEqual((bad.valid_count, bad.error_count), (1, 1), bad.error_ids.mapped('message'))
        with self.assertRaises(UserError):
            bad.action_import()
        self.assertFalse(new_bpu.line_ids.filtered(lambda line: line.service_id == self.svc_pm), 'rien d’intégré')
        good = self.import_file(connector, [[self.bpu.name, 'fo-pm', 'A10', '250,00'],
                                            [self.bpu.name, 'FO-RACC', 'A11', '180.5']], director)
        good.action_import()
        self.assertEqual(good.state, 'done')
        prices = {line.service_id: line.price_unit for line in new_bpu.line_ids}
        self.assertEqual((prices[self.svc_pm], prices[self.svc_racc], prices[self.service]), (250.0, 180.5, 1000.0))
        new_bpu.with_user(director).action_activate()
        self.assertEqual(self.bpu.state, 'closed')

        # 1 et 2. Client centralisé, affaire numérotée automatiquement.
        affair = self.env['project.project'].with_user(pm).create({
            'name': 'Déploiement FTTH (recette)', 'telecom_affair_type': 'client', 'partner_id': self.client.id,
            'telecom_operator_id': self.operator.id, 'agency_id': self.mrs.id,
            'cost_center_id': self.cc_mrs_fiber.id})
        self.assertRegex(affair.reference, r'^NGT-\d{4}-\d{4}$')
        # 3. Agence → centre de coûts : un centre d'une autre agence est refusé ; une agence à un seul centre le
        # propose d'office.
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            affair.with_user(self.user_dir_sud).cost_center_id = self.cc_nce
        nice = self.env['project.project'].with_user(self.user_dir_sud).create({
            'name': 'Affaire Nice', 'telecom_affair_type': 'client', 'partner_id': self.client.id,
            'agency_id': self.nce.id})
        self.assertEqual(nice.cost_center_id, self.cc_nce)
        self.assertEqual(affair.cost_center_id, self.cc_mrs_fiber)
        self.assertEqual(affair.telecom_price_list_id, new_bpu, 'BPU actif du client proposé')

        order = self.env['sale.order'].with_user(pm).create({
            'partner_id': self.client_contact.id, 'project_id': affair.id, 'client_order_ref': 'CDE-REC-001',
            'order_line': [Command.create({'product_id': self.svc_pm.product_id.id, 'product_uom_qty': 40}),
                           Command.create({'product_id': self.svc_racc.product_id.id, 'product_uom_qty': 200})]})
        order.action_confirm()
        self.assertEqual(order.amount_untaxed, 40 * 250.0 + 200 * 180.5)
        # 5. Commande : pas de doublon (même numéro de commande du client).
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.env['sale.order'].with_user(pm).create({
                'partner_id': self.client.id, 'project_id': affair.id, 'client_order_ref': 'CDE-REC-001',
                'order_line': [Command.create({'product_id': self.svc_pm.product_id.id, 'product_uom_qty': 1})]})
        Budget = self.env['telecom.project.budget.line'].with_user(pm)
        Budget.create({'project_id': affair.id, 'nature': 'labor', 'initial_amount': 12000.0})
        Budget.create({'project_id': affair.id, 'nature': 'subcontracting', 'initial_amount': 25000.0})
        affair.with_user(pm).action_telecom_start()
        site = self.env['telecom.project.site'].with_user(pm).create({
            'project_id': affair.id, 'code': 'PM-REC', 'name': 'PM recette'})
        task = self.env['project.task'].with_user(pm).create({
            'name': 'Raccordements PM-REC', 'project_id': affair.id, 'telecom_site_id': site.id,
            'telecom_technician_id': self.tech_employee.id})

        # 6. Déclaration de production par le technicien : quantités valorisées au prix du BPU.
        Production = self.env['telecom.production']
        prod = Production.with_user(tech).create({
            'project_id': affair.id, 'task_id': task.id,
            'line_ids': [Command.create({'service_id': self.svc_pm.id, 'qty_declared': 10}),
                         Command.create({'service_id': self.svc_racc.id, 'qty_declared': 100})]})
        prod.action_declare()
        prod_pm = prod.with_user(pm)
        prod_pm.action_start_review()
        prod_pm.order_id = order  # la commande client est indiquée par le responsable, pas par le technicien
        prod_pm.line_ids.filtered(lambda line: line.service_id == self.svc_racc).qty_validated = 90
        prod_pm.action_validate()
        self.assertEqual(prod_pm.amount_validated, 10 * 250.0 + 90 * 180.5)
        with self.assertRaises(AccessError):
            prod.with_user(tech).read(['amount_validated'])  # le technicien ne voit pas les montants
        prod_pm.action_submit()

        # 9. Rejet opérateur : retour motivé, traité, puis nouvelle acceptation.
        reason = self.env.ref('telecom_production.rejection_reason_quantity')
        self.env['telecom.production.reject.wizard'].with_user(pm).create({
            'production_ids': [Command.set(prod.ids)], 'origin': 'client', 'reason_id': reason.id,
            'comment': '5 raccordements non conformes'}).action_confirm()
        self.assertEqual(prod.state, 'rejected')
        prod_pm.action_to_correct()
        # Le technicien corrige sa déclaration (5 raccordements retirés) et la déclare de nouveau.
        prod.with_user(tech).line_ids.filtered(lambda line: line.service_id == self.svc_racc).qty_declared = 95
        prod.with_user(tech).action_declare()
        prod_pm.action_start_review()
        prod_pm.line_ids.filtered(lambda line: line.service_id == self.svc_racc).qty_validated = 85
        prod_pm.line_ids.filtered(lambda line: line.service_id == self.svc_pm).qty_validated = 10
        prod_pm.action_validate()
        prod_pm.action_submit()
        self.env['telecom.production.accept.wizard'].with_user(pm).create({
            'production_ids': [Command.set(prod.ids)], 'date': date(2027, 3, 31),
            'reference': 'PV-REC-001'}).action_confirm()
        prod_pm.action_make_billable()
        self.assertEqual(prod.rejection_count, 1)
        accepted = 10 * 250.0 + 85 * 180.5

        # 7. Pointage du technicien : temps affecté à l'affaire, au site et au centre de coûts.
        line = self.env['account.analytic.line'].with_user(tech).create({
            'project_id': affair.id, 'task_id': task.id, 'employee_id': self.tech_employee.id,
            'date': date(2027, 3, 15), 'name': 'Raccordements', 'telecom_activity_id': self.activity.id,
            'telecom_time_start': 8.0, 'telecom_time_end': 17.0, 'telecom_break_hours': 1.0})
        line.action_telecom_submit()
        with self.assertRaises(UserError):
            line.with_user(tech).action_telecom_validate()  # pas de validation de ses propres heures
        line.with_user(pm).action_telecom_validate()
        line_sudo = line.sudo()
        self.assertEqual((line_sudo.unit_amount, line_sudo.telecom_site_id, line_sudo.amount), (8.0, site, -320.0))
        self.assertEqual(line_sudo.telecom_cost_center_id, self.cc_mrs_fiber)
        column = self.cc_mrs_fiber.analytic_account_id.plan_id._column_name()
        self.assertEqual(line_sudo[column], self.cc_mrs_fiber.analytic_account_id)

        # 8. Validation : historique conservé (qui, quand, quel changement d'état).
        states = self.audit(prod).mapped('new_value')
        self.assertGreaterEqual(len(states), 10)
        self.assertIn(pm, self.audit(prod).user_id)
        self.assertTrue(self.audit(line.sudo()), 'validation des heures historisée')

        # Coûts : sous-traitance commandée sur l'affaire.
        purchase = self.env['purchase.order'].with_user(pm).create({
            'partner_id': self.subcontractor.id, 'project_id': affair.id,
            'order_line': [Command.create({'product_id': self.prod_subcontracting.id, 'product_qty': 1,
                                           'price_unit': 8000.0, 'tax_ids': [Command.set([])]})]})
        purchase.button_confirm()

        # 10. Facturation par le contrôle de gestion : pas de double facturation.
        invoice = self.invoice(prod, user=finance)
        self.assertEqual(invoice.amount_untaxed, accepted)
        self.assertEqual(prod.state, 'invoiced')
        with self.assertRaises((UserError, AccessError, ValidationError)):
            self.invoice(prod, user=finance)
        with self.assertRaises(UserError):
            invoice.with_user(finance).button_draft()

        # 11. Export comptable : rapprochement correct, pas de double export.
        Export = self.env['telecom.accounting.export'].with_user(finance)
        export = Export.create({'date_to': date(2027, 12, 31)})
        export.action_load_moves()
        export.action_generate()
        self.assertEqual((export.move_count, export.total_debit), (1, invoice.amount_total))
        export.write({'reported_move_count': 1, 'reported_total': invoice.amount_total - 1})
        with self.assertRaises(UserError):
            export.action_done()  # écart d'un euro : le lot n'est pas déclaré intégré
        export.write({'reported_total': invoice.amount_total})
        export.action_done()
        self.assertEqual(invoice.telecom_export_state, 'exported')
        again = Export.create({'date_to': date(2027, 12, 31)})
        again.action_load_moves()
        self.assertFalse(again.line_ids, 'une pièce exportée ne se réexporte pas')

        # 12. Contrôle de gestion : marge recalculée à chaque nouvelle source de coût.
        engine = self.env['telecom.margin.engine']
        figures = engine._compute(affair)[affair.id]
        self.assertEqual(figures['cost_committed'], 320.0 + 8000.0)
        self.assertEqual(figures['margin_accepted'], accepted - 8320.0)
        self.assertEqual(figures['invoiced'], accepted)
        self.env['purchase.order'].with_user(pm).create({
            'partner_id': self.subcontractor.id, 'project_id': affair.id,
            'order_line': [Command.create({'product_id': self.prod_subcontracting.id, 'product_qty': 1,
                                           'price_unit': 2000.0, 'tax_ids': [Command.set([])]})]}).button_confirm()
        self.assertEqual(engine._compute(affair)[affair.id]['margin_accepted'], accepted - 10320.0)
        self.assertEqual(affair.with_user(finance).telecom_margin_accepted, accepted - 10320.0)

        # 13. Droits : chaque profil ne voit que ses agences, et pas les montants réservés.
        self.assertFalse(self.env['project.project'].with_user(self.user_tech_lyo).search([('id', '=', affair.id)]))
        with self.assertRaises(AccessError):
            self.env['account.move'].with_user(self.user_tech_lyo).search([('id', '=', invoice.id)])
        finance_lyo = new_test_user(
            self.env, login='cdg_lyo', name='Contrôle de gestion Lyon', groups='telecom_core.group_telecom_finance',
            telecom_agency_ids=[(6, 0, self.lyo.ids)], telecom_agency_id=self.lyo.id)
        self.assertFalse(self.env['account.move'].with_user(finance_lyo).search([('id', '=', invoice.id)]))
        self.assertTrue(self.env['account.move'].with_user(finance).search([('id', '=', invoice.id)]))
        self.assertTrue(self.env['project.project'].with_user(self.user_dir_sud).search([('id', '=', affair.id)]))
        self.assertTrue(self.env['project.project'].with_user(self.user_management).search([('id', '=', affair.id)]))
        with self.assertRaises(AccessError):
            affair.with_user(tech).read(['telecom_margin_accepted'])
        with self.assertRaises(AccessError):
            self.env['telecom.accounting.export'].with_user(pm).search([])
        with self.assertRaises(AccessError):
            self.env['telecom.employee.cost'].with_user(pm).search([])
        # Trace inaltérable : le journal d'audit ne se modifie ni ne se supprime.
        with self.assertRaises((AccessError, UserError)):
            self.audit(prod)[:1].sudo().unlink()
        self.assertRegex(export.reference, r'^EXPC-\d{4}-\d{4}$')
