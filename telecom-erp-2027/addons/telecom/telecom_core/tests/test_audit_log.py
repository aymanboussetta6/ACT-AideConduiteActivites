from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import TelecomCoreCase


@tagged('post_install', '-at_install', 'telecom')
class TestTelecomAuditLog(TelecomCoreCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.activity = cls.env['telecom.activity'].create({'name': 'Audit', 'code': 'AUDT'})
        cls.activity.write({'name': 'Audit modifié'})
        cls.log = cls.env['telecom.audit.log'].search([
            ('model', '=', 'telecom.activity'), ('res_id', '=', cls.activity.id), ('operation', '=', 'write'),
        ])

    def test_log_cannot_be_modified_even_by_superuser(self):
        with self.assertRaises(UserError):
            self.log.sudo().write({'new_value': 'falsifié'})
        self.assertEqual(self.log.new_value, 'Audit modifié')

    def test_log_cannot_be_deleted_even_by_superuser(self):
        with self.assertRaises(UserError):
            self.log.sudo().unlink()
        self.assertTrue(self.log.exists())

    def test_users_cannot_create_logs_directly(self):
        with self.assertRaises(AccessError):
            self.env['telecom.audit.log'].with_user(self.user_finance).create({
                'model': 'telecom.activity', 'res_id': self.activity.id, 'operation': 'other',
            })

    def test_log_visibility(self):
        Log = self.env['telecom.audit.log']
        self.assertTrue(Log.with_user(self.user_finance).search([('id', '=', self.log.id)]))
        self.assertTrue(Log.with_user(self.user_management).search([('id', '=', self.log.id)]))
        with self.assertRaises(AccessError):
            Log.with_user(self.user_field).search([('id', '=', self.log.id)])
        with self.assertRaises(AccessError):
            Log.with_user(self.user_pm).search([('id', '=', self.log.id)])

    def test_log_keeps_user_login(self):
        activity = self.env['telecom.activity'].with_user(self.user_admin).create({'name': 'Par admin', 'code': 'PADM'})
        log = self.audit_logs(activity, 'create')
        self.assertEqual(log.user_id, self.user_admin)
        self.assertEqual(log.user_login, 'admin_fonctionnel')

    def test_open_record_action(self):
        action = self.log.action_open_record()
        self.assertEqual((action['res_model'], action['res_id']), ('telecom.activity', self.activity.id))
