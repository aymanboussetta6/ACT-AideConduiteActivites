from odoo.addons.telecom_agency.tests.common import TelecomAgencyCase
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import tagged


@tagged('post_install', '-at_install', 'telecom')
class TestAgencyVisibility(TelecomAgencyCase):
    """Règle RG-22 : chacun ne voit que les données de ses agences ; la direction générale voit tout."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Doc = cls.env['test.telecom.agency.document']
        cls.doc_mrs = Doc.create({'name': 'Affaire Marseille', 'agency_id': cls.mrs.id})
        cls.doc_nce = Doc.create({'name': 'Affaire Nice', 'agency_id': cls.nce.id})
        cls.doc_lyo = Doc.create({'name': 'Affaire Lyon', 'agency_id': cls.lyo.id})
        cls.all_docs = cls.doc_mrs | cls.doc_nce | cls.doc_lyo

    def visible(self, user):
        return self.env['test.telecom.agency.document'].with_user(user).search([('id', 'in', self.all_docs.ids)])

    def test_agency_user_sees_own_agency_only(self):
        self.assertEqual(self.visible(self.user_tech_mrs), self.doc_mrs)
        with self.assertRaises(AccessError):
            self.doc_lyo.with_user(self.user_tech_mrs).read(['name'])

    def test_direction_sees_attached_agencies(self):
        self.assertEqual(self.visible(self.user_dir_sud), self.doc_mrs | self.doc_nce)

    def test_management_sees_everything(self):
        self.assertEqual(self.visible(self.user_management), self.all_docs)

    def test_user_without_agency_sees_nothing(self):
        self.assertFalse(self.visible(self.user_no_agency))

    def test_cannot_create_or_move_to_unauthorized_agency(self):
        Doc = self.env['test.telecom.agency.document'].with_user(self.user_tech_mrs)
        with self.assertRaises(AccessError):
            Doc.create({'name': 'Hors périmètre', 'agency_id': self.lyo.id})
        with self.assertRaises(AccessError):
            self.doc_mrs.with_user(self.user_tech_mrs).write({'agency_id': self.lyo.id})

    def test_new_document_defaults(self):
        Doc = self.env['test.telecom.agency.document']
        doc = Doc.with_user(self.user_tech_mrs).create({'name': 'Nouvelle affaire'})
        self.assertEqual(doc.agency_id, self.mrs)
        self.assertFalse(doc.cost_center_id, 'deux centres à Marseille : pas de choix imposé')
        doc_nice = Doc.with_user(self.user_dir_sud).create({'name': 'Affaire Nice 2'})
        self.assertEqual((doc_nice.agency_id, doc_nice.cost_center_id), (self.nce, self.cc_nce))

    def test_cost_center_must_match_agency(self):
        with self.assertRaises(ValidationError):
            self.doc_mrs.cost_center_id = self.cc_lyo
        with self.assertRaises(ValidationError):
            self.doc_mrs.agency_id = self.dir_sud

    def test_authorization_change_is_immediate(self):
        self.assertFalse(self.visible(self.user_no_agency))
        self.user_no_agency.telecom_agency_ids = self.lyo
        self.assertEqual(self.visible(self.user_no_agency), self.doc_lyo)
        self.user_no_agency.telecom_agency_ids = False
        self.assertFalse(self.visible(self.user_no_agency))

    def test_authorization_from_agency_side_and_hierarchy_change(self):
        # Autorisation donnée depuis la fiche agence (champ « Utilisateurs autorisés »).
        self.lyo.user_ids = [(4, self.user_no_agency.id)]
        self.assertEqual(self.visible(self.user_no_agency), self.doc_lyo)
        # Lyon rattachée à la Direction Sud : le directeur Sud la voit aussitôt.
        self.lyo.parent_id = self.dir_sud
        self.assertEqual(self.visible(self.user_dir_sud), self.all_docs)
