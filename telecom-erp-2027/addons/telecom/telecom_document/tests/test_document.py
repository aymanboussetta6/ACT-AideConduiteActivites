import base64

from odoo.addons.telecom_production.tests.common import TelecomProductionCase
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

FILE_V1 = base64.b64encode(b'photo v1').decode()
FILE_V2 = base64.b64encode(b'photo v2').decode()


@tagged('post_install', '-at_install', 'telecom')
class TestTelecomDocument(TelecomProductionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.type_photo = cls.env.ref('telecom_document.document_type_photo')
        cls.type_doe = cls.env.ref('telecom_document.document_type_doe')
        cls.type_pv = cls.env.ref('telecom_document.document_type_acceptance')
        cls.production = cls.new_production(qty=3)

    def new_document(self, doc_type=None, user=None, **values):
        vals = {'type_id': (doc_type or self.type_photo).id, 'file': FILE_V1, 'file_name': 'pm01.jpg'}
        if (doc_type or self.type_photo).scope == 'production':
            vals['production_id'] = self.production.id
        vals.update(values)
        Document = self.env['telecom.document']
        return (Document.with_user(user) if user else Document).create(vals)

    def test_links_from_production(self):
        document = self.new_document()
        self.assertEqual(document.name, 'pm01.jpg')
        self.assertEqual((document.project_id, document.site_id, document.task_id),
                         (self.affair, self.site, self.task))
        self.assertEqual(document.agency_id, self.mrs)
        self.assertEqual((document.version, document.state), (1, 'current'))
        self.assertEqual(self.production.document_ids, document)
        self.assertEqual(self.affair.telecom_document_count, 1)

    def test_links_consistency(self):
        other = self.create_affair('Autre affaire')
        other_site = self.env['telecom.project.site'].create({'project_id': other.id, 'code': 'X', 'name': 'X'})
        with self.assertRaises(ValidationError):
            self.new_document(self.type_doe, project_id=self.affair.id, site_id=other_site.id)
        with self.assertRaises(ValidationError):  # un DOE se rattache à un site
            self.new_document(self.type_doe, project_id=self.affair.id)
        with self.assertRaises(ValidationError):  # une photo se rattache à une déclaration
            self.new_document(self.type_photo, project_id=self.affair.id, production_id=False)
        standard = self.env['project.project'].create({'name': 'Projet standard'})
        with self.assertRaises(ValidationError):
            self.new_document(self.type_pv, project_id=standard.id)
        self.new_document(self.type_doe, project_id=self.affair.id, site_id=self.site.id)

    def test_versions(self):
        v1 = self.new_document(name='Photos PM-01')
        with self.assertRaises(UserError):
            v1.file = FILE_V2  # un fichier déposé ne se modifie pas
        with self.assertRaises(UserError):
            v1.site_id = False
        v1.note = 'Vue d’ensemble'
        v2 = self.env['telecom.document'].with_context(**v1.action_new_version()['context']).create(
            {'file': FILE_V2, 'file_name': 'pm01-v2.jpg', 'production_id': False})
        self.assertEqual((v2.version, v2.previous_id, v2.production_id, v2.name), (2, v1, self.production,
                                                                                  'Photos PM-01'))
        self.assertEqual((v1.state, v1.next_id), ('superseded', v2))
        self.assertEqual(v2.display_name, 'Photos PM-01 (v2)')
        self.assertEqual(self.production.document_ids, v2)
        self.assertEqual(self.env['telecom.document'].search(v1.action_open_versions()['domain']), v1 | v2)
        with self.assertRaises(UserError):
            v1.name = 'Renommé'
        with self.assertRaises(UserError):
            v1.action_new_version()
        with self.assertRaises(UserError):
            v1.unlink()  # historique conservé
        v1.note = 'Remplacé suite au rejet'  # le commentaire reste possible
        # Supprimer une version déposée par erreur rétablit la précédente.
        v2.unlink()
        self.assertEqual((v1.state, v1.next_id), ('current', self.env['telecom.document']))
        unlinked = self.env['telecom.audit.log'].search([('model', '=', 'telecom.document'),
                                                         ('operation', '=', 'unlink')])
        self.assertEqual(len(unlinked), 1)

    def test_required_documents_for_validation(self):
        self.type_photo.required_for_validation = True
        self.production.action_declare()
        production = self.production.with_user(self.user_pm_mrs)
        production.action_start_review()
        with self.assertRaisesRegex(UserError, 'Photos de réalisation'):
            production.action_validate()
        self.new_document(user=self.user_tech_mrs)
        production.action_validate()
        self.assertEqual(production.state, 'validated')
        # Justificatifs figés une fois la déclaration validée.
        with self.assertRaises(UserError):
            self.new_document()
        with self.assertRaises(UserError):
            production.document_ids.unlink()
        with self.assertRaises(UserError):
            production.document_ids.name = 'Renommé'
        production.document_ids.note = 'Vu au contrôle'
        # La reprise en correction rouvre les justificatifs.
        production._telecom_reject('internal', self.reason, 'Photo floue')
        self.new_document(name='Photo nette')

    def test_required_by_activity(self):
        activity = self.env['telecom.activity'].create({'name': 'Vidéosurveillance', 'code': 'VIDEO-TEST'})
        self.type_photo.write({'required_for_validation': True, 'activity_ids': [(6, 0, activity.ids)]})
        self.assertFalse(self.production._telecom_missing_document_types())
        self.service.activity_id = activity
        self.assertEqual(self.production._telecom_missing_document_types(), self.type_photo)
        with self.assertRaises(ValidationError):  # seul un type de niveau déclaration peut être requis
            self.type_doe.required_for_validation = True

    def test_access(self):
        affair_lyo = self.create_affair('Affaire Lyon', agency=self.lyo)
        doc_lyo = self.new_document(self.type_pv, project_id=affair_lyo.id)
        doc_mrs = self.new_document(user=self.user_tech_mrs)
        Document = self.env['telecom.document']
        both = doc_lyo | doc_mrs
        self.assertEqual(Document.with_user(self.user_tech_mrs).search([('id', 'in', both.ids)]), doc_mrs)
        self.assertEqual(Document.with_user(self.user_management).search([('id', 'in', both.ids)]), both)
        with self.assertRaises(AccessError):
            self.new_document(self.type_pv, user=self.user_tech_mrs, project_id=affair_lyo.id)
        # Suppression : l'auteur ou un responsable d'affaires.
        doc_admin = self.new_document()
        with self.assertRaises(AccessError):
            doc_admin.with_user(self.user_tech_mrs).unlink()
        doc_admin.with_user(self.user_pm_mrs).unlink()
        doc_mrs.with_user(self.user_tech_mrs).unlink()
        # Les types se consultent, seuls les administrateurs les modifient.
        self.assertTrue(self.type_photo.with_user(self.user_tech_mrs).name)
        with self.assertRaises(AccessError):
            self.type_photo.with_user(self.user_pm_mrs).required_for_validation = True
