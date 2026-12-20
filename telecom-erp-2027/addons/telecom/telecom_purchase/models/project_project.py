from odoo import fields, models

from .purchase_order import CONFIRMED_STATES

FINANCE_GROUPS = 'telecom_core.group_telecom_project_manager,telecom_core.group_telecom_finance'


class ProjectProject(models.Model):
    _inherit = 'project.project'

    telecom_purchase_count = fields.Integer(string="Commandes d'achat", compute='_compute_telecom_purchases',
                                            compute_sudo=True, groups=FINANCE_GROUPS)
    telecom_purchase_committed = fields.Monetary(
        string='Achats et sous-traitance engagés', currency_field='telecom_currency_id',
        compute='_compute_telecom_purchases', compute_sudo=True, groups=FINANCE_GROUPS,
        help="Montant HT des commandes d'achat confirmées de l'affaire.")
    telecom_subcontracting_committed = fields.Monetary(
        string='dont sous-traitance', currency_field='telecom_currency_id',
        compute='_compute_telecom_purchases', compute_sudo=True, groups=FINANCE_GROUPS)

    def _telecom_purchase_figures(self):
        """{affaire: [nombre de commandes, engagé, dont sous-traitance, demandes de prix non confirmées]}"""
        result = {}
        if not self.ids:
            return result
        orders = self.env['purchase.order'].sudo().search(
            [('project_id', 'in', self.ids), ('state', '!=', 'cancel')])
        for order in orders:
            figures = result.setdefault(order.project_id.id, [0, 0.0, 0.0, 0])
            figures[0] += 1
            if order.state not in CONFIRMED_STATES:
                figures[3] += 1
                continue
            company = order.company_id
            for line in order.order_line.filtered(lambda line: not line.display_type):
                amount = order.currency_id._convert(line.price_subtotal, company.currency_id, company,
                                                    fields.Date.to_date(order.date_order))
                figures[1] += amount
                if line.telecom_cost_nature == 'subcontracting':
                    figures[2] += amount
        return result

    def _compute_telecom_purchases(self):
        figures = self._telecom_purchase_figures()
        for project in self:
            count, committed, subcontracting, _rfq = figures.get(project.id, (0, 0.0, 0.0, 0))
            project.telecom_purchase_count = count
            project.telecom_purchase_committed = committed
            project.telecom_subcontracting_committed = subcontracting

    def _telecom_margin_sources_missing(self):
        return [source for source in super()._telecom_margin_sources_missing() if source != self.env._('achats')]

    def _telecom_margin_limit_items(self):
        items = super()._telecom_margin_limit_items()
        rfq = self._telecom_purchase_figures().get(self._origin.id or self.id, (0, 0.0, 0.0, 0))[3]
        if rfq:
            items.append(self.env._('%(count)s demande(s) de prix non confirmée(s), non comptée(s)', count=rfq))
        return items

    def action_telecom_open_purchases(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Achats'),
            'res_model': 'purchase.order',
            'view_mode': 'list,form',
            'domain': [('project_id', '=', self.id)],
            'context': {'default_project_id': self.id},
        }
