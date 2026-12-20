import re

from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged

from .common import TelecomProjectCase

REFERENCE = re.compile(r'^NGT-(\d{4})-(\d{4})$')


@tagged('post_install', '-at_install', 'telecom')
class TestTelecomAffair(TelecomProjectCase):

    def logs(self, record, operation):
        return self.env['telecom.audit.log'].search([
            ('model', '=', record._name), ('res_id', '=', record.id), ('operation', '=', operation)], order='id')

    def test_numbering(self):
        first = self.create_affair('Déploiement FTTH lot 1')
        second = self.create_affair('Déploiement FTTH lot 2')
        match_1, match_2 = REFERENCE.match(first.reference), REFERENCE.match(second.reference)
        self.assertTrue(match_1 and match_2, (first.reference, second.reference))
        self.assertEqual(int(match_2.group(2)), int(match_1.group(2)) + 1)
        self.assertEqual(first.display_name, f'{first.reference} – Déploiement FTTH lot 1')
        self.assertIn(first, self.env['project.project'].search([('display_name', 'ilike', first.reference)]))
        # Une copie reçoit un nouveau numéro, dans l'état « à lancer ».
        copy = first.copy()
        self.assertNotEqual(copy.reference, first.reference)
        self.assertEqual(copy.telecom_state, 'draft')

    def test_standard_project_unchanged(self):
        project = self.env['project.project'].create({'name': 'Projet interne divers'})
        self.assertFalse(project.reference)
        self.assertFalse(project.telecom_affair_type)
        self.assertEqual(project.display_name, 'Projet interne divers')
        # Transformé en affaire, il reçoit un numéro.
        project.write({'telecom_affair_type': 'internal', 'agency_id': self.nce.id})
        self.assertEqual(project.cost_center_id, self.cc_nce)
        self.assertRegex(project.reference, REFERENCE)
        with self.assertRaises(UserError):
            project.telecom_affair_type = False

    def test_default_type_from_context(self):
        affair = self.env['project.project'].with_context(default_telecom_affair_type='client').create({
            'name': 'Affaire du menu', 'partner_id': self.client.id, 'agency_id': self.nce.id})
        self.assertRegex(affair.reference, REFERENCE)
        self.assertTrue(affair.allow_billable)
        self.assertEqual(affair.telecom_price_list_id, self.bpu)

    def test_required_fields(self):
        # Marseille a deux centres de coûts : pas de choix automatique.
        with self.assertRaises(ValidationError):
            self.env['project.project'].create({
                'name': 'Sans centre', 'telecom_affair_type': 'client', 'partner_id': self.client.id,
                'agency_id': self.mrs.id})
        with self.assertRaises(ValidationError):
            self.create_affair('Sans client', partner_id=False)
        with self.assertRaises(ValidationError):
            self.create_affair('Centre d’une autre agence', cost_center=self.cc_lyo)
        internal = self.create_affair('Affaire interne', telecom_affair_type='internal', partner_id=False)
        self.assertTrue(internal.reference)

    def test_workflow(self):
        affair = self.create_affair()
        self.assertEqual(affair.privacy_visibility, 'employees')
        self.assertFalse(affair.collaborator_ids)
        with self.assertRaises(UserError):
            affair.write({'telecom_state': 'in_progress'})
        with self.assertRaises(UserError):
            affair.action_telecom_close()
        affair.action_telecom_start()
        affair.action_telecom_hold()
        affair.action_telecom_start()
        affair.action_telecom_done()
        affair.action_telecom_close()
        self.assertEqual(affair.telecom_state, 'closed')
        self.assertEqual(self.logs(affair, 'state').mapped('new_value'),
                         ['En cours', 'Suspendue', 'En cours', 'Travaux terminés', 'Clôturée'])
        # Clôturée : données métier figées, suppression interdite ; le reste du projet Odoo vit.
        with self.assertRaises(UserError):
            affair.name = 'Renommée'
        with self.assertRaises(UserError):
            affair.agency_id = self.nce
        with self.assertRaises(UserError):
            affair.unlink()
        affair.description = '<p>Retour d’expérience</p>'
        with self.assertRaises(UserError):
            self.env['project.project'].create({'name': 'Projet standard'}).action_telecom_start()

    def test_cancel_and_delete(self):
        affair = self.create_affair()
        affair.action_telecom_start()
        with self.assertRaises(UserError):
            affair.unlink()
        affair.action_telecom_hold()
        affair.action_telecom_cancel()
        affair.action_telecom_reset()
        self.assertEqual(affair.telecom_state, 'draft')
        affair_id = affair.id
        affair.unlink()
        # Affaire ouverte au portail par choix : les accès portail ne bloquent pas la suppression.
        shared = self.create_affair(privacy_visibility='portal')
        self.assertTrue(shared.collaborator_ids)
        shared.unlink()
        self.assertTrue(self.env['telecom.audit.log'].search_count([
            ('model', '=', 'project.project'), ('res_id', '=', affair_id), ('operation', '=', 'unlink')]))

    def test_audit(self):
        affair = self.create_affair()
        affair.write({'telecom_works_manager_id': self.user_dir_sud.id})
        log = self.logs(affair, 'write').filtered(lambda line: line.field_name == 'telecom_works_manager_id')
        self.assertEqual((log.field_name, log.new_value), ('telecom_works_manager_id', 'Directeur Sud'))

    def test_budget_rules(self):
        affair = self.create_affair()
        Budget = self.env['telecom.project.budget.line']
        labor = Budget.create({'project_id': affair.id, 'nature': 'labor', 'initial_amount': 40000.0})
        self.assertEqual(labor.current_amount, 40000.0)
        labor.initial_amount = 45000.0
        self.assertEqual(labor.current_amount, 45000.0)
        # Saisie depuis l'écran : le budget révisé envoyé à 0 suit quand même le budget initial.
        from_form = Budget.create({'project_id': affair.id, 'nature': 'purchases', 'initial_amount': 300.0,
                                   'current_amount': 0.0})
        self.assertEqual(from_form.current_amount, 300.0)
        from_form.unlink()
        temp = Budget.create({'project_id': affair.id, 'nature': 'other', 'initial_amount': 10.0})
        temp.unlink()

        affair.action_telecom_start()
        with self.assertRaises(UserError):
            labor.initial_amount = 50000.0
        with self.assertRaises(UserError):
            labor.unlink()
        with self.assertRaises(UserError):
            Budget.create({'project_id': affair.id, 'nature': 'travel', 'initial_amount': 500.0})
        travel = Budget.create({'project_id': affair.id, 'nature': 'travel', 'current_amount': 500.0})
        self.assertEqual((travel.initial_amount, travel.current_amount), (0.0, 500.0))
        labor.write({'current_amount': 47000.0, 'note': 'Avenant n°1'})
        log = self.logs(labor, 'write')[-1]
        self.assertEqual((log.field_name, log.old_value, log.new_value), ('current_amount', '45000.0', '47000.0'))

        standard = self.env['project.project'].create({'name': 'Projet standard'})
        with self.assertRaises(ValidationError):
            Budget.create({'project_id': standard.id, 'nature': 'labor', 'initial_amount': 1.0})

        affair.action_telecom_done()
        affair.action_telecom_close()
        with self.assertRaises(UserError):
            labor.current_amount = 1.0

    def test_financial_scenario(self):
        """Scénario du cahier des charges : commande 100 000, budget de coûts 75 000 -> marge initiale 25 000."""
        affair = self.create_affair('NGT scénario financier')
        affair.invalidate_recordset()
        self.assertIn('aucune commande confirmée', affair.telecom_margin_limits)
        self.assertIn('budget de coûts non saisi', affair.telecom_margin_limits)

        order = self.create_order(affair, qty=100)
        self.assertEqual(order.amount_untaxed, 100000.0)
        order.action_confirm()
        Budget = self.env['telecom.project.budget.line']
        Budget.create({'project_id': affair.id, 'nature': 'labor', 'initial_amount': 45000.0})
        Budget.create({'project_id': affair.id, 'nature': 'subcontracting', 'initial_amount': 30000.0})
        affair.invalidate_recordset()
        self.assertEqual(affair.telecom_order_count, 1)
        self.assertEqual(affair.telecom_ordered_amount, 100000.0)
        self.assertEqual(affair.telecom_budget_initial, 75000.0)
        self.assertEqual(affair.telecom_margin_initial, 25000.0)
        self.assertAlmostEqual(affair.telecom_margin_initial_rate, 25.0)
        self.assertNotIn('aucune commande', affair.telecom_margin_limits)
        # Tant qu'un module source (production, facturation, pointage, achats) n'est pas installé, la limite l'indique.
        if affair._telecom_margin_sources_missing():
            self.assertIn('sources non encore intégrées', affair.telecom_margin_limits)
        else:
            self.assertNotIn('sources non encore intégrées', affair.telecom_margin_limits)

        # Révision du budget après lancement : la marge initiale ne bouge pas.
        affair.action_telecom_start()
        affair.telecom_budget_line_ids.filtered(lambda line: line.nature == 'labor').current_amount = 50000.0
        affair.invalidate_recordset()
        self.assertEqual(affair.telecom_budget_current, 80000.0)
        self.assertEqual(affair.telecom_margin_current, 20000.0)
        self.assertAlmostEqual(affair.telecom_margin_current_rate, 20.0)
        self.assertEqual(affair.telecom_margin_initial, 25000.0)

    def test_cost_center_analytic_on_affair(self):
        """Le compte analytique du centre de coûts est porté par l'affaire (RG-07), et suit ses changements."""
        column = self.env['telecom.cost.center']._get_analytic_plan()._column_name()
        affair = self.create_affair('Affaire imputée', cost_center=self.cc_mrs_fiber)
        self.assertEqual(affair[column], self.cc_mrs_fiber.analytic_account_id)
        affair.cost_center_id = self.cc_mrs_radio
        self.assertEqual(affair[column], self.cc_mrs_radio.analytic_account_id)
        standard = self.env['project.project'].create({'name': 'Projet standard'})
        self.assertFalse(standard[column])
