from odoo import fields, models

from .account_move import CUSTOMER_TYPES

FINANCE_GROUPS = 'telecom_core.group_telecom_project_manager,telecom_core.group_telecom_finance'


class ProjectProject(models.Model):
    _inherit = 'project.project'

    telecom_invoice_count = fields.Integer(string='Factures', compute='_compute_telecom_invoicing',
                                           compute_sudo=True, groups=FINANCE_GROUPS)
    telecom_invoiced = fields.Monetary(
        string='Facturé HT', currency_field='telecom_currency_id', compute='_compute_telecom_invoicing',
        compute_sudo=True, groups=FINANCE_GROUPS, help='Factures validées moins avoirs validés, hors taxes.')
    telecom_paid = fields.Monetary(
        string='Encaissé TTC', currency_field='telecom_currency_id', compute='_compute_telecom_invoicing',
        compute_sudo=True, groups=FINANCE_GROUPS, help='Part réglée des factures validées (moins les avoirs).')
    telecom_overdue = fields.Monetary(
        string='Factures échues non réglées TTC', currency_field='telecom_currency_id',
        compute='_compute_telecom_invoicing', compute_sudo=True, groups=FINANCE_GROUPS)
    telecom_draft_invoice_count = fields.Integer(string='Factures en brouillon', compute='_compute_telecom_invoicing',
                                                 compute_sudo=True, groups=FINANCE_GROUPS)

    def _telecom_invoicing_figures(self):
        """{affaire: [factures validées, facturé HT, encaissé TTC, échu TTC, brouillons]} (devise de la société)."""
        result = {}
        if not self.ids:
            return result
        today = fields.Date.context_today(self)
        moves = self.env['account.move'].sudo().search([
            ('telecom_project_id', 'in', self.ids), ('move_type', 'in', CUSTOMER_TYPES),
            ('state', 'in', ('draft', 'posted'))])
        for move in moves:
            figures = result.setdefault(move.telecom_project_id.id, [0, 0.0, 0.0, 0.0, 0])
            if move.state == 'draft':
                figures[4] += 1
                continue
            figures[0] += 1
            figures[1] += move.amount_untaxed_signed
            figures[2] += move.amount_total_signed - move.amount_residual_signed
            if move.move_type == 'out_invoice' and move.invoice_date_due and move.invoice_date_due < today:
                figures[3] += move.amount_residual_signed
        return result

    def _compute_telecom_invoicing(self):
        figures = self._telecom_invoicing_figures()
        for project in self:
            count, invoiced, paid, overdue, drafts = figures.get(project.id, (0, 0.0, 0.0, 0.0, 0))
            project.telecom_invoice_count = count
            project.telecom_invoiced = invoiced
            project.telecom_paid = paid
            project.telecom_overdue = overdue
            project.telecom_draft_invoice_count = drafts

    def _telecom_margin_sources_missing(self):
        return [source for source in super()._telecom_margin_sources_missing()
                if source != self.env._('facturation')]

    def _telecom_margin_limit_items(self):
        items = super()._telecom_margin_limit_items()
        drafts = self._telecom_invoicing_figures().get(self._origin.id or self.id, (0, 0.0, 0.0, 0.0, 0))[4]
        if drafts:
            items.append(self.env._('%(count)s facture(s) en brouillon, non comptée(s)', count=drafts))
        return items

    def action_telecom_open_invoices(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Factures'),
            'res_model': 'account.move',
            'view_mode': 'list,form',
            'domain': [('telecom_project_id', '=', self.id), ('move_type', 'in', CUSTOMER_TYPES)],
            'context': {'default_move_type': 'out_invoice'},
        }

    def action_telecom_open_billing_wizard(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Facturer la production'),
            'res_model': 'telecom.billing.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_project_id': self.id},
        }
