from datetime import date

from odoo.addons.telecom_production.tests.common import TelecomProductionCase
from odoo.tests import new_test_user


class TelecomBillingCase(TelecomProductionCase):
    """Affaire de production avec plan comptable, contrôle de gestion et productions facturables."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        company = cls.env.company
        if not company.chart_template:
            cls.env['account.chart.template'].try_loading('fr', company, install_demo=False)
        cls.user_finance = new_test_user(
            cls.env, login='cdg_mrs', name='Contrôle de gestion Marseille',
            groups='telecom_core.group_telecom_finance',
            telecom_agency_ids=[(6, 0, cls.mrs.ids)], telecom_agency_id=cls.mrs.id)

    def billable(self, qty=10.0, reference=None, order=None, **values):
        production = self.new_production(qty=qty, order_id=(order or self.order).id, **values)
        production = self.accept(production, reference=reference or f'BON-{qty}')
        production.action_make_billable()
        return production

    def invoice(self, productions, user=None, post=True):
        wizard = self.env['telecom.billing.wizard'].with_user(user or self.user_finance).create({
            'project_id': productions.project_id.id,
            'production_ids': [(6, 0, productions.ids)],
            'invoice_date': date(2027, 4, 30),
        })
        action = wizard.action_create_invoices()
        invoices = self.env['account.move'].browse(action.get('res_id') or action['domain'][0][2])
        if post:
            invoices.action_post()
        return invoices
