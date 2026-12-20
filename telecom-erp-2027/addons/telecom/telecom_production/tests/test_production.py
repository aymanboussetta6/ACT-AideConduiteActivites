import base64
import re
from datetime import date

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from .common import TelecomProductionCase


@tagged('post_install', '-at_install', 'telecom')
class TestTelecomProduction(TelecomProductionCase):

    def logs(self, record, operation):
        return self.env['telecom.audit.log'].search([
            ('model', '=', record._name), ('res_id', '=', record.id), ('operation', '=', operation)], order='id')

    def test_creation_defaults(self):
        production = self.new_production()
        self.assertRegex(production.reference, re.compile(r'^PROD-\d{4}-\d{5}$'))
        self.assertEqual(production.agency_id, self.mrs)
        self.assertEqual(production.cost_center_id, self.affair.cost_center_id)
        # Repris de l'intervention : site, équipe et ses membres.
        self.assertEqual(production.site_id, self.site)
        self.assertEqual(production.team_id, self.team)
        self.assertEqual(production.technician_ids.employee_id, self.tech_employee | self.tech_employee_2)
        line = production.line_ids
        self.assertEqual((line.price_unit, line.price_source, line.price_line_id), (1000.0, 'bpu', self.bpu.line_ids))
        self.assertEqual(production.amount_declared, 10000.0)

    def test_defaults_from_task_with_empty_form_values(self):
        # Valeurs vides explicites, comme celles envoyées par le formulaire.
        production = self.new_production(site_id=False, team_id=False, technician_ids=[])
        self.assertEqual((production.site_id, production.team_id), (self.site, self.team))
        self.assertEqual(len(production.technician_ids), 2)

    def test_consistency(self):
        other = self.create_affair('Autre affaire')
        other_site = self.env['telecom.project.site'].create({'project_id': other.id, 'code': 'X', 'name': 'X'})
        with self.assertRaises(ValidationError):
            self.new_production(site_id=other_site.id)
        standard = self.env['project.project'].create({'name': 'Projet standard'})
        with self.assertRaises(ValidationError):
            self.new_production(project_id=standard.id, task_id=False)
        other_order = self.create_order(other)
        with self.assertRaises(ValidationError):
            self.new_production(order_id=other_order.id)

    def test_affair_state(self):
        draft_affair = self.create_affair('Affaire non lancée')
        production = self.new_production(project_id=draft_affair.id, task_id=False)
        with self.assertRaises(UserError):
            production.action_declare()
        self.affair.action_telecom_done()
        self.affair.action_telecom_close()
        with self.assertRaises(UserError):
            self.new_production()

    def test_full_workflow(self):
        production = self.new_production(qty=10, user=self.user_tech_mrs)
        production.action_declare()
        self.assertEqual((production.state, production.declared_by_id), ('declared', self.user_tech_mrs))
        # Le technicien ne contrôle pas sa propre production.
        with self.assertRaises(AccessError):
            production.action_start_review()

        production = production.with_user(self.user_pm_mrs)
        production.action_start_review()
        self.assertEqual(production.line_ids.qty_validated, 10)
        with self.assertRaises(UserError):
            production.line_ids.qty_declared = 12
        production.line_ids.qty_validated = 8
        with self.assertRaises(ValidationError):
            production.line_ids.qty_validated = 11
        production.action_validate()
        self.assertEqual(production.amount_validated, 8000.0)
        self.assertEqual(production.validated_by_id, self.user_pm_mrs)
        with self.assertRaises(UserError):
            production.line_ids.qty_validated = 7
        with self.assertRaises(UserError):
            production.date = date(2027, 1, 1)
        production.action_submit()
        with self.assertRaises(UserError):
            production._telecom_accept(production.date)  # acceptation non justifiée
        production._telecom_accept(production.date, reference='Courriel du 12/03')
        self.assertEqual((production.state, production.acceptance_ref), ('accepted', 'Courriel du 12/03'))

        with self.assertRaises(UserError):
            production.action_make_billable()  # commande non indiquée
        production.order_id = self.order
        production.action_make_billable()
        self.assertEqual(production.state, 'billable')
        self.assertEqual(self.logs(production, 'state').mapped('new_value'), [
            'Déclarée', 'En contrôle', 'Validée en interne', 'Transmise au client',
            'Acceptée par le client', 'Éligible à facturation'])

        # Facturée (phase 6) : verrouillée, sans retour possible (RG-09).
        production.sudo().telecom_set_state('invoiced')
        with self.assertRaises(UserError):
            production.sudo().telecom_set_state('billable')
        with self.assertRaises(UserError):
            production.sudo().order_id = False
        with self.assertRaises(UserError):
            production.sudo().unlink()

    def test_internal_correction(self):
        production = self.new_production(qty=5)
        production.action_declare()
        production.with_user(self.user_pm_mrs).action_start_review()
        production.with_user(self.user_pm_mrs)._telecom_reject('internal', self.reason, 'Compter les PTO posés')
        self.assertEqual(production.state, 'to_correct')
        self.assertEqual(production.line_ids.qty_validated, 0.0)
        rejection = production.rejection_ids
        self.assertEqual((rejection.origin, rejection.reason_id, rejection.user_id),
                         ('internal', self.reason, self.user_pm_mrs))
        with self.assertRaises(UserError):
            rejection.comment = 'modifié'
        with self.assertRaises(UserError):
            rejection.unlink()
        production.line_ids.qty_declared = 4
        production.action_declare()
        self.assertEqual(production.state, 'declared')
        with self.assertRaises(UserError):
            production.with_user(self.user_pm_mrs)._telecom_reject('internal', self.reason, '')

    def test_client_rejection_is_not_billable(self):
        production = self.new_production(qty=5, order_id=self.order.id)
        production.action_declare()
        production = production.with_user(self.user_pm_mrs)
        production.action_start_review()
        production.action_validate()
        production.action_submit()
        production._telecom_reject('client', self.reason, 'Refus opérateur : 3 PTO non conformes')
        self.assertEqual(production.state, 'rejected')
        # RG-08 : une production rejetée ne devient pas facturable.
        with self.assertRaises(UserError):
            production.action_make_billable()
        production.action_to_correct()
        production.line_ids.qty_declared = 2
        production.action_declare()
        self.accept(production)
        production.action_make_billable()
        self.assertEqual(production.amount_validated, 2000.0)
        self.assertEqual(len(production.rejection_ids), 1)

    def test_price_frozen_and_manual_price(self):
        production = self.new_production(qty=1)
        production.action_declare()
        # Nouvelle version du BPU à 1 200 € : la déclaration garde le prix de sa saisie.
        v2 = self.env['telecom.price.list'].browse(self.bpu.action_new_version()['res_id'])
        v2.line_ids.price_unit = 1200.0
        v2.action_activate()
        self.affair.telecom_price_list_id = v2
        self.assertEqual(production.line_ids.price_unit, 1000.0)
        self.assertEqual(self.new_production(qty=1).line_ids.price_unit, 1200.0)

        # Prestation hors BPU : déclaration impossible sans prix saisi par un responsable.
        manual = self.new_production(line_ids=[(0, 0, {'service_id': self.extra_service.id, 'qty_declared': 3})])
        self.assertEqual((manual.line_ids.price_unit, manual.line_ids.price_source), (0.0, 'manual'))
        with self.assertRaises(UserError):
            manual.action_declare()
        manual.line_ids.with_user(self.user_pm_mrs).price_unit = 50.0
        manual.action_declare()
        log = self.logs(manual.line_ids, 'write')
        self.assertEqual((log.field_name, log.new_value), ('price_unit', '50.0'))

    def test_lines_and_deletion(self):
        production = self.new_production()
        with self.assertRaises(UserError):
            production.line_ids.qty_validated = 1
        with self.assertRaises(ValidationError):
            production.line_ids.qty_declared = -1
        production.action_declare()
        with self.assertRaises(UserError):
            production.unlink()
        with self.assertRaises(UserError):
            production.technician_ids.unlink()
        production.action_back_to_draft()
        production.unlink()

    def test_financial_scenario_accepted_production(self):
        """Scénario de recette : production acceptée 80 000 € sur une commande de 100 000 €."""
        for qty in (50, 30):
            self.accept(self.new_production(qty=qty))
        pending = self.new_production(qty=5)
        pending.action_declare()
        self.affair.invalidate_recordset()
        self.assertEqual(self.affair.telecom_production_accepted, 80000.0)
        self.assertEqual(self.affair.telecom_production_pending, 5000.0)
        self.assertEqual(self.affair.telecom_production_to_invoice, 80000.0)
        self.assertEqual(self.affair.telecom_production_count, 3)
        self.assertEqual(self.affair.telecom_ordered_amount, 100000.0)
        self.assertNotIn('production', self.affair.telecom_margin_limits)

    def test_wizards(self):
        productions = self.new_production(qty=2) | self.new_production(qty=3)
        productions.action_declare()
        productions = productions.with_user(self.user_pm_mrs)
        productions.action_start_review()
        productions.action_validate()
        productions.action_submit()
        reject = self.env['telecom.production.reject.wizard'].with_user(self.user_pm_mrs).create({
            'production_ids': [(6, 0, productions[1].ids)], 'origin': 'client',
            'reason_id': self.reason.id, 'comment': 'Hors périmètre de la commande'})
        reject.action_confirm()
        self.assertEqual(productions[1].state, 'rejected')
        accept = self.env['telecom.production.accept.wizard'].with_user(self.user_pm_mrs).create({
            'production_ids': [(6, 0, productions[0].ids)],
            'proof': base64.b64encode(b'%PDF-1.4 PV').decode(), 'proof_name': 'pv.pdf'})
        accept.action_confirm()
        self.assertEqual((productions[0].state, productions[0].acceptance_proof_name), ('accepted', 'pv.pdf'))
        self.assertEqual(productions[0].acceptance_proof.content, b'%PDF-1.4 PV')
