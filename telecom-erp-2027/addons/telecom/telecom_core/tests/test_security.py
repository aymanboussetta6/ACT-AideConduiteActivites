from odoo.tests import tagged

from .common import TelecomCoreCase


@tagged('post_install', '-at_install', 'telecom')
class TestTelecomGroups(TelecomCoreCase):

    def assertHasGroups(self, user, xmlids):
        for xmlid in xmlids:
            self.assertTrue(user.has_group(xmlid), f'{user.login} devrait avoir {xmlid}')

    def assertNotHasGroups(self, user, xmlids):
        for xmlid in xmlids:
            self.assertFalse(user.has_group(xmlid), f'{user.login} ne devrait pas avoir {xmlid}')

    def test_group_hierarchy(self):
        self.assertHasGroups(self.user_field, ['base.group_user', 'telecom_core.group_telecom_user'])
        self.assertNotHasGroups(self.user_field, [
            'telecom_core.group_telecom_project_manager', 'telecom_core.group_telecom_finance'])

        self.assertHasGroups(self.user_pm, ['telecom_core.group_telecom_user'])
        self.assertNotHasGroups(self.user_pm, [
            'telecom_core.group_telecom_finance', 'telecom_core.group_telecom_management'])

        self.assertHasGroups(self.user_finance, ['telecom_core.group_telecom_user'])
        self.assertNotHasGroups(self.user_finance, [
            'telecom_core.group_telecom_project_manager', 'telecom_core.group_telecom_admin'])

        # La direction générale voit tout : opérations et finance.
        self.assertHasGroups(self.user_management, [
            'telecom_core.group_telecom_operations_director',
            'telecom_core.group_telecom_project_manager',
            'telecom_core.group_telecom_finance',
        ])
        self.assertNotHasGroups(self.user_management, ['telecom_core.group_telecom_admin'])

        self.assertHasGroups(self.user_admin, ['telecom_core.group_telecom_management'])

    def test_menus_by_profile(self):
        config_menu = self.env.ref('telecom_core.menu_telecom_config')
        audit_menu = self.env.ref('telecom_core.menu_telecom_traceability')
        root = self.env.ref('telecom_core.menu_telecom_root')

        def visible(user):
            return self.env['ir.ui.menu'].with_user(user)._visible_menu_ids()

        # Le socle n'a pas encore d'écran pour le terrain : Odoo masque un menu racine sans sous-menu
        # accessible. Les modules métiers (pointage, production) le rendront visible.
        self.assertNotIn(config_menu.id, visible(self.user_field))
        self.assertIn(root.id, visible(self.user_finance))
        self.assertNotIn(audit_menu.id, visible(self.user_field))
        self.assertIn(audit_menu.id, visible(self.user_finance))
        self.assertIn(config_menu.id, visible(self.user_admin))
