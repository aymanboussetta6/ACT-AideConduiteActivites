import re
from datetime import date

from psycopg2 import IntegrityError

from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged
from odoo.tools import mute_logger


@tagged('post_install', '-at_install', 'telecom')
class TestTelecomMixins(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Document = cls.env['test.telecom.document']

    def logs(self, record, operation):
        return self.env['telecom.audit.log'].search([
            ('model', '=', record._name), ('res_id', '=', record.id), ('operation', '=', operation),
        ], order='id')

    # --- Numérotation -------------------------------------------------------------------------

    def test_reference_is_generated_per_year(self):
        doc_2027 = self.Document.create({'name': 'A', 'date': date(2027, 3, 1)})
        doc_2027_bis = self.Document.create({'name': 'B', 'date': date(2027, 6, 1)})
        doc_2028 = self.Document.create({'name': 'C', 'date': date(2028, 1, 15)})
        self.assertRegex(doc_2027.reference, r'^TST-2027-\d{4}$')
        self.assertEqual(int(doc_2027_bis.reference[-4:]), int(doc_2027.reference[-4:]) + 1)
        # Numérotation remise à zéro chaque année.
        self.assertEqual(doc_2028.reference, 'TST-2028-0001')

    def test_reference_not_copied_and_unique(self):
        doc = self.Document.create({'name': 'Original'})
        copy = doc.copy()
        self.assertTrue(re.match(r'^TST-\d{4}-\d{4}$', copy.reference))
        self.assertNotEqual(copy.reference, doc.reference)
        with mute_logger('odoo.sql_db'), self.assertRaises(IntegrityError), self.cr.savepoint():
            self.Document.create({'name': 'Doublon', 'reference': doc.reference})

    def test_missing_sequence_is_reported(self):
        self.env.ref('test_telecom_core.seq_test_telecom_document').unlink()
        with self.assertRaises(UserError):
            self.Document.create({'name': 'Sans séquence'})

    # --- Workflow -----------------------------------------------------------------------------

    def test_allowed_transitions_are_audited(self):
        doc = self.Document.create({'name': 'Production site 75001'})
        doc.telecom_set_state('declared')
        doc.telecom_set_state('validated', comment='Contrôle photos OK')
        self.assertEqual(doc.state, 'validated')
        logs = self.logs(doc, 'state')
        self.assertEqual(logs.mapped('old_value'), ['Brouillon', 'Déclaré'])
        self.assertEqual(logs.mapped('new_value'), ['Déclaré', 'Validé'])
        self.assertEqual(logs[-1].comment, 'Contrôle photos OK')

    def test_forbidden_transition(self):
        doc = self.Document.create({'name': 'Saut'})
        with self.assertRaises(UserError):
            doc.telecom_set_state('invoiced')
        self.assertEqual(doc.state, 'draft')
        self.assertFalse(self.logs(doc, 'state'))

    def test_state_cannot_be_written_directly(self):
        doc = self.Document.create({'name': 'Direct'})
        with self.assertRaises(UserError):
            doc.write({'state': 'validated'})

    def test_cannot_create_in_advanced_state(self):
        with self.assertRaises(UserError):
            self.Document.create({'name': 'Déjà facturé', 'state': 'invoiced'})

    def test_invoiced_record_is_locked(self):
        doc = self.Document.create({'name': 'À facturer', 'amount': 1000})
        for state in ('declared', 'validated', 'invoiced'):
            doc.telecom_set_state(state)
        with self.assertRaises(UserError):
            doc.write({'amount': 2000})
        self.assertEqual(doc.amount, 1000)
        # Champ explicitement autorisé après verrouillage.
        doc.write({'note': 'Facture FA-2027-0012'})
        # Plus aucune transition depuis « Facturé » : pas de double facturation.
        with self.assertRaises(UserError):
            doc.telecom_set_state('invoiced')
        with self.assertRaises(UserError):
            doc.unlink()

    def test_batch_transition_is_all_or_nothing(self):
        ok = self.Document.create({'name': 'OK'})
        ko = self.Document.create({'name': 'KO'})
        ok.telecom_set_state('declared')
        with self.assertRaises(UserError):
            (ok | ko).telecom_set_state('validated')
        self.assertEqual((ok.state, ko.state), ('declared', 'draft'))

    def test_unlink_only_in_draft(self):
        draft = self.Document.create({'name': 'Brouillon'})
        declared = self.Document.create({'name': 'Déclaré'})
        declared.telecom_set_state('declared')
        with self.assertRaises(UserError):
            declared.unlink()
        draft_id = draft.id
        draft.unlink()
        self.assertTrue(self.env['telecom.audit.log'].search_count([
            ('model', '=', 'test.telecom.document'), ('res_id', '=', draft_id), ('operation', '=', 'unlink'),
        ]))

    # --- Historisation ------------------------------------------------------------------------

    def test_audited_fields(self):
        doc = self.Document.create({'name': 'Montant', 'amount': 100.0})
        self.assertEqual(len(self.logs(doc, 'create')), 1)
        doc.write({'amount': 150.5, 'note': 'non historisé'})
        log = self.logs(doc, 'write')
        self.assertEqual(log.field_name, 'amount')
        self.assertEqual((log.old_value, log.new_value), ('100.0', '150.5'))

    # --- Options pour les modèles natifs ------------------------------------------------------

    def test_options_for_native_models(self):
        Partial = self.env['test.telecom.partial.document']
        plain = Partial.create({'name': 'Non numéroté'})
        numbered = Partial.create({'name': 'Numéroté', 'numbered': True})
        self.assertFalse(plain.reference)
        self.assertRegex(numbered.reference, r'^TST-\d{4}-\d{4}$')

        # Champ d'état renommé : écriture directe interdite, transition historisée.
        with self.assertRaises(UserError):
            plain.write({'telecom_state': 'done'})
        plain.telecom_set_state('done', comment='Terminé')
        log = self.logs(plain, 'state')
        self.assertEqual((log.field_name, log.old_value, log.new_value), ('telecom_state', 'Brouillon', 'Terminé'))

        # Verrouillage limité aux champs déclarés.
        plain.write({'description': 'Toujours modifiable'})
        with self.assertRaises(UserError):
            plain.write({'amount': 10.0})
        with self.assertRaises(UserError):
            plain.unlink()
