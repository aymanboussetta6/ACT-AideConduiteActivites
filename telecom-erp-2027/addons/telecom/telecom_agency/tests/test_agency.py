from psycopg2 import IntegrityError

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.tools import mute_logger

from .common import TelecomAgencyCase


@tagged('post_install', '-at_install', 'telecom')
class TestTelecomAgency(TelecomAgencyCase):

    def test_hierarchy_and_names(self):
        self.assertEqual(self.mrs.code, 'MRS', 'code mis en majuscules')
        self.assertEqual(self.mrs.complete_name, 'Direction Sud / Marseille')
        self.dir_sud.name = 'Direction Méditerranée'
        self.assertEqual(self.nce.complete_name, 'Direction Méditerranée / Nice')
        self.assertEqual(self.dir_sud._get_operational_agencies(), self.mrs | self.nce)
        self.assertEqual((self.dir_sud | self.lyo)._get_operational_agencies(), self.mrs | self.nce | self.lyo)

    def test_code_unique(self):
        with mute_logger('odoo.sql_db'), self.assertRaises(IntegrityError), self.cr.savepoint():
            self.env['telecom.agency'].create({'name': 'Autre Marseille', 'code': 'MRS'})

    def test_no_cycle(self):
        sub = self.env['telecom.agency'].create({
            'name': 'Sous-direction', 'code': 'SDIR', 'kind': 'direction', 'parent_id': self.dir_sud.id})
        with self.assertRaises(UserError):  # Odoo refuse la boucle avant même notre contrainte
            self.dir_sud.parent_id = sub

    def test_parent_must_be_direction(self):
        with self.assertRaises(ValidationError):
            self.env['telecom.agency'].create({'name': 'Aubagne', 'code': 'AUB', 'parent_id': self.mrs.id})

    def test_direction_with_children_stays_direction(self):
        with self.assertRaises(ValidationError):
            self.dir_sud.kind = 'agency'

    def test_counts_and_actions(self):
        self.assertEqual(self.mrs.cost_center_count, 2)
        action = self.mrs.action_open_cost_centers()
        self.assertEqual(action['domain'], [('agency_id', '=', self.mrs.id)])

    def test_changes_are_audited(self):
        self.mrs.manager_id = self.user_dir_sud
        log = self.env['telecom.audit.log'].search([
            ('model', '=', 'telecom.agency'), ('res_id', '=', self.mrs.id), ('field_name', '=', 'manager_id')])
        self.assertEqual(log.new_value, 'Directeur Sud')

    def test_access_rights(self):
        # Référentiel lisible par tous les profils ERP Télécom, modifiable par l'administrateur fonctionnel.
        self.assertTrue(self.env['telecom.agency'].with_user(self.user_tech_mrs).search([]))
        with self.assertRaises(AccessError):
            self.mrs.with_user(self.user_dir_sud).write({'name': 'Marseille 2'})
        self.mrs.with_user(self.user_admin).write({'name': 'Marseille Centre'})
        self.assertEqual(self.mrs.name, 'Marseille Centre')
