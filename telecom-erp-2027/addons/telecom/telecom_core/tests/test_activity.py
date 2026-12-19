from psycopg2 import IntegrityError

from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tools import mute_logger

from .common import TelecomCoreCase


@tagged('post_install', '-at_install', 'telecom')
class TestTelecomActivity(TelecomCoreCase):

    def test_default_activities_loaded(self):
        codes = set(self.env['telecom.activity'].search([]).mapped('code'))
        self.assertTrue({'PROD', 'ETUD', 'DEPL', 'ATTE', 'FORM', 'ADMI'} <= codes)

    def test_code_unique(self):
        with mute_logger('odoo.sql_db'), self.assertRaises(IntegrityError), self.cr.savepoint():
            self.env['telecom.activity'].create({'name': 'Doublon', 'code': 'PROD'})

    def test_admin_manages_activities(self):
        activity = self.env['telecom.activity'].with_user(self.user_admin).create({
            'name': 'Mesures radio', 'code': 'MESU', 'category': 'production',
        })
        activity.write({'is_billable': False})
        self.assertFalse(activity.is_billable)

    def test_field_user_reads_but_cannot_edit(self):
        activities = self.env['telecom.activity'].with_user(self.user_field).search([])
        self.assertTrue(activities)
        with self.assertRaises(AccessError):
            activities[0].write({'name': 'Modifié'})
        with self.assertRaises(AccessError):
            self.env['telecom.activity'].with_user(self.user_field).create({'name': 'X', 'code': 'X'})

    def test_activity_changes_are_audited(self):
        activity = self.env['telecom.activity'].create({'name': 'Tirage câble', 'code': 'TIRA'})
        self.assertEqual(len(self.audit_logs(activity, 'create')), 1)

        activity.write({'name': 'Tirage de câble', 'is_billable': False, 'sequence': 99})
        logs = self.audit_logs(activity, 'write')
        # « sequence » n'est pas un champ historisé : seules deux lignes.
        self.assertEqual(sorted(logs.mapped('field_name')), ['is_billable', 'name'])
        billable = logs.filtered(lambda log: log.field_name == 'is_billable')
        self.assertEqual((billable.old_value, billable.new_value), ('Oui', 'Non'))
        self.assertEqual(billable.user_id, self.env.user)

        # Une écriture sans changement réel ne crée pas de ligne.
        activity.write({'name': 'Tirage de câble'})
        self.assertEqual(len(self.audit_logs(activity, 'write')), 2)

    def test_selection_values_are_readable_in_audit(self):
        activity = self.env['telecom.activity'].create({'name': 'Trajet', 'code': 'TRAJ', 'category': 'production'})
        activity.write({'category': 'travel'})
        log = self.audit_logs(activity, 'write')
        self.assertEqual((log.old_value, log.new_value), ('Production terrain', 'Déplacement'))

    def test_unlink_is_audited(self):
        activity = self.env['telecom.activity'].create({'name': 'Temporaire', 'code': 'TEMP'})
        activity_id = activity.id
        activity.unlink()
        log = self.env['telecom.audit.log'].search([
            ('model', '=', 'telecom.activity'), ('res_id', '=', activity_id), ('operation', '=', 'unlink'),
        ])
        self.assertEqual(log.record_name, 'Temporaire')
