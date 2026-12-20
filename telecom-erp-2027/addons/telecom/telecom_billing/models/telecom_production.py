from odoo import fields, models

FINANCE_GROUPS = 'telecom_core.group_telecom_project_manager,telecom_core.group_telecom_finance'


class TelecomProduction(models.Model):
    _inherit = 'telecom.production'

    invoice_ids = fields.Many2many('account.move', string='Factures', compute='_compute_invoice_ids',
                                   compute_sudo=True, groups=FINANCE_GROUPS)
    invoice_count = fields.Integer(string='Nombre de factures', compute='_compute_invoice_ids', compute_sudo=True,
                                   groups=FINANCE_GROUPS)
    is_being_invoiced = fields.Boolean(
        string='En cours de facturation', compute='_compute_invoice_ids', compute_sudo=True,
        search='_search_is_being_invoiced', groups=FINANCE_GROUPS,
        help='Éligible, déjà reprise sur une facture en brouillon.')

    def _compute_invoice_ids(self):
        for production in self:
            invoices = production.line_ids.invoice_line_id.move_id
            production.invoice_ids = invoices
            production.invoice_count = len(invoices)
            production.is_being_invoiced = production.state == 'billable' and bool(invoices)

    def _search_is_being_invoiced(self, operator, value):
        if operator not in ('=', '!=') or not isinstance(value, bool):
            return NotImplemented
        positive = (operator == '=') == value
        linked = self.env['telecom.production.line'].sudo().search(
            [('invoice_line_id', '!=', False), ('production_id.state', '=', 'billable')]).production_id
        return [('id', 'in' if positive else 'not in', linked.ids)]

    def action_open_invoices(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Factures'),
            'res_model': 'account.move',
            'view_mode': 'list,form',
            'domain': [('id', 'in', self.invoice_ids.ids)],
        }

    def action_open_billing_wizard(self):
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Facturer la production'),
            'res_model': 'telecom.billing.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_production_ids': self.ids,
                        'default_project_id': self.project_id[:1].id},
        }
