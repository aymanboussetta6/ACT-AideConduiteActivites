from odoo import Command, api, fields, models
from odoo.addons.telecom_core.models.telecom_workflow_mixin import CTX_TRANSITION
from odoo.exceptions import AccessError, UserError


class TelecomBillingWizard(models.TransientModel):
    """Facture la production éligible d'une affaire : une facture par commande client (RG-08, RG-09, RG-47)."""
    _name = 'telecom.billing.wizard'
    _description = 'Facturation de la production'

    project_id = fields.Many2one('project.project', string='Affaire', required=True,
                                 domain="[('telecom_affair_type', '=', 'client')]")
    production_ids = fields.Many2many(
        'telecom.production', string='Productions à facturer',
        domain="[('project_id', '=', project_id), ('state', '=', 'billable'), ('is_being_invoiced', '=', False)]",
        compute='_compute_production_ids', store=True, readonly=False)
    invoice_date = fields.Date(string='Date de facture', default=fields.Date.context_today)
    amount = fields.Monetary(string='Montant HT', compute='_compute_amount', currency_field='currency_id')
    currency_id = fields.Many2one(related='project_id.telecom_currency_id')

    @api.depends('project_id')
    def _compute_production_ids(self):
        for wizard in self:
            if wizard.production_ids and wizard.production_ids.project_id == wizard.project_id:
                continue
            wizard.production_ids = self.env['telecom.production'].search([
                ('project_id', '=', wizard.project_id.id), ('state', '=', 'billable'),
                ('is_being_invoiced', '=', False)]) if wizard.project_id else False

    @api.depends('production_ids')
    def _compute_amount(self):
        for wizard in self:
            wizard.amount = sum(wizard.production_ids.sudo().mapped('amount_validated'))

    def _check_productions(self):
        if not self.env.user.has_group('telecom_core.group_telecom_finance'):
            raise AccessError(self.env._('La facturation est réservée au contrôle de gestion et à la direction.'))
        if not self.production_ids:
            raise UserError(self.env._('Aucune production éligible à facturer.'))
        for production in self.production_ids.sudo():
            if production.project_id != self.project_id:
                raise UserError(self.env._('%(prod)s n’appartient pas à l’affaire.', prod=production.display_name))
            if production.state != 'billable':
                raise UserError(self.env._(
                    '%(prod)s n’est pas éligible à facturation (état « %(state)s ») : seule une production acceptée '
                    'par le client, avec sa commande, se facture.',
                    prod=production.display_name, state=production._telecom_state_label(production.state)))
            if production.line_ids.filtered('invoice_line_id'):
                raise UserError(self.env._('%(prod)s est déjà sur une facture.', prod=production.display_name))

    @api.model
    def _order_line_for(self, line):
        order_line = line.order_line_id
        if not order_line:
            order_line = line.production_id.order_id.order_line.filtered(
                lambda ol: ol.product_id == line.service_id.product_id and not ol.display_type)[:1]
        return order_line

    def _prepare_invoice(self, order, productions):
        project = self.project_id.sudo()
        distribution = project._get_analytic_distribution()
        lines, production_lines = [], self.env['telecom.production.line']
        for production in productions:
            for line in production.line_ids.filtered('qty_validated'):
                order_line = self._order_line_for(line)
                label = f'{production.reference} – {line.service_id.display_name}'
                if production.site_id:
                    label += f' – {production.site_id.display_name}'
                vals = {
                    'product_id': line.service_id.product_id.id,
                    'name': label,
                    'quantity': line.qty_validated,
                    'price_unit': line.price_unit,
                    'analytic_distribution': distribution,
                }
                if order_line:
                    vals['sale_line_ids'] = [Command.set(order_line.ids)]
                    vals['tax_ids'] = [Command.set(order_line.tax_ids.ids)]
                    vals['product_uom_id'] = order_line.product_uom_id.id
                lines.append(Command.create(vals))
                production_lines |= line
        partner = order.partner_invoice_id or order.partner_id
        return {
            'move_type': 'out_invoice',
            'partner_id': partner.id,
            'invoice_date': self.invoice_date,
            'invoice_origin': order.name,
            'ref': order.client_order_ref or project.telecom_client_ref or False,
            'fiscal_position_id': order.fiscal_position_id.id,
            'invoice_payment_term_id': order.payment_term_id.id,
            'currency_id': order.currency_id.id,
            'company_id': order.company_id.id,
            'invoice_line_ids': lines,
        }, production_lines

    def action_create_invoices(self):
        self.ensure_one()
        self._check_productions()
        productions = self.production_ids.sudo()
        Move = self.env['account.move'].with_context(default_move_type='out_invoice')
        invoices = self.env['account.move']
        for order in productions.order_id:
            to_invoice = productions.filtered(lambda p, order=order: p.order_id == order)
            vals, production_lines = self._prepare_invoice(order, to_invoice)
            invoice = Move.create(vals)
            invoice_lines = invoice.invoice_line_ids.filtered(lambda line: line.display_type == 'product').sorted('id')
            for production_line, invoice_line in zip(production_lines, invoice_lines, strict=True):
                production_line.with_context(**{CTX_TRANSITION: True}).invoice_line_id = invoice_line
            invoices |= invoice
        action = {
            'type': 'ir.actions.act_window',
            'name': self.env._('Factures'),
            'res_model': 'account.move',
            'context': {'default_move_type': 'out_invoice'},
        }
        if len(invoices) == 1:
            action.update(view_mode='form', res_id=invoices.id)
        else:
            action.update(view_mode='list,form', domain=[('id', 'in', invoices.ids)])
        return action
