from odoo.tests import TransactionCase, new_test_user


class TelecomCoreCase(TransactionCase):
    """Utilisateurs de test, un par profil ERP Télécom."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user_field = new_test_user(cls.env, login='tech_terrain', name='Technicien Terrain',
                                       groups='telecom_core.group_telecom_user')
        cls.user_pm = new_test_user(cls.env, login='resp_affaires', name="Responsable d'affaires",
                                    groups='telecom_core.group_telecom_project_manager')
        cls.user_finance = new_test_user(cls.env, login='daf', name='DAF',
                                         groups='telecom_core.group_telecom_finance')
        cls.user_management = new_test_user(cls.env, login='direction', name='Direction',
                                            groups='telecom_core.group_telecom_management')
        cls.user_admin = new_test_user(cls.env, login='admin_fonctionnel', name='Administrateur fonctionnel',
                                       groups='telecom_core.group_telecom_admin')

    def audit_logs(self, record, operation=None):
        domain = [('model', '=', record._name), ('res_id', '=', record.id)]
        if operation:
            domain.append(('operation', '=', operation))
        return self.env['telecom.audit.log'].sudo().search(domain, order='id')
