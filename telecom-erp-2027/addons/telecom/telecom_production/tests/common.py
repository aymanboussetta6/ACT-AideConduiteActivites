from odoo.addons.telecom_project.tests.common import TelecomProjectCase


class TelecomProductionCase(TelecomProjectCase):
    """Affaire marseillaise en cours, avec commande confirmée, site et intervention."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.extra_service = cls.env['telecom.service'].create({'code': 'HORS-BPU', 'name': 'Prestation hors BPU'})
        cls.affair = cls.create_affair('Affaire production')
        cls.order = cls.create_order(cls.affair, qty=100)
        cls.order.action_confirm()
        cls.affair.action_telecom_start()
        cls.site = cls.env['telecom.project.site'].create({
            'project_id': cls.affair.id, 'code': 'PM-01', 'name': 'Point de mutualisation 1'})
        cls.task = cls.env['project.task'].create({
            'name': 'Raccordements PM-01', 'project_id': cls.affair.id, 'telecom_site_id': cls.site.id,
            'telecom_team_id': cls.team.id})
        cls.reason = cls.env.ref('telecom_production.rejection_reason_quantity')

    @classmethod
    def new_production(cls, qty=10.0, user=None, **values):
        vals = {
            'project_id': cls.affair.id,
            'task_id': cls.task.id,
            'line_ids': [(0, 0, {'service_id': cls.service.id, 'qty_declared': qty})],
        }
        vals.update(values)
        Production = cls.env['telecom.production']
        return (Production.with_user(user) if user else Production).create(vals)

    def accept(self, production, user=None, reference='BON-001'):
        if production.state in ('draft', 'to_correct'):
            production.action_declare()
        production = production.with_user(user or self.user_pm_mrs)
        production.action_start_review()
        production.action_validate()
        production.action_submit()
        production._telecom_accept(production.date, reference=reference)
        return production
