from odoo.addons.telecom_project.tests.common import TelecomProjectCase
from odoo.tests import new_test_user, tagged
from odoo.tools.safe_eval import safe_eval

DASHBOARDS = {
    'menu_dashboard_dg': 'user_management',
    'menu_dashboard_daf': 'user_finance',
    'menu_dashboard_ops': 'user_dir_sud',
    'menu_dashboard_pm': 'user_pm_mrs',
}


@tagged('post_install', '-at_install', 'telecom')
class TestTelecomDashboard(TelecomProjectCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user_finance = new_test_user(
            cls.env, login='daf', name='DAF', groups='telecom_core.group_telecom_finance',
            telecom_agency_ids=[(6, 0, cls.dir_sud.ids)], telecom_agency_id=cls.mrs.id)

    def test_each_profile_opens_its_dashboard(self):
        """Chaque profil voit son tableau de bord et peut ouvrir chacune de ses analyses."""
        Menu = self.env['ir.ui.menu']
        for menu_xmlid, user_attr in DASHBOARDS.items():
            user = getattr(self, user_attr)
            root = self.env.ref(f'telecom_dashboard.{menu_xmlid}')
            visible = Menu.with_user(user)._visible_menu_ids()
            self.assertIn(root.id, visible, f'{menu_xmlid} invisible pour {user.login}')
            for menu in root.child_id:
                self.assertIn(menu.id, visible, f'{menu.complete_name} invisible pour {user.login}')
                action = menu.action.sudo()
                context = dict(self.env.context, uid=user.id)
                domain = safe_eval(action.domain or '[]', {'uid': user.id, 'context': context})
                self.env[action.res_model].with_user(user).search_count(domain)

    def test_dashboards_are_reserved(self):
        Menu = self.env['ir.ui.menu']
        dg = self.env.ref('telecom_dashboard.menu_dashboard_dg').id
        daf = self.env.ref('telecom_dashboard.menu_dashboard_daf').id
        self.assertNotIn(dg, Menu.with_user(self.user_pm_mrs)._visible_menu_ids())
        self.assertNotIn(daf, Menu.with_user(self.user_pm_mrs)._visible_menu_ids())
        self.assertNotIn(self.env.ref('telecom_dashboard.menu_telecom_dashboard_root').id,
                         Menu.with_user(self.user_tech_mrs)._visible_menu_ids())
