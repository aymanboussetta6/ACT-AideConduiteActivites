from odoo import api, fields, models
from odoo.addons.telecom_core.models.telecom_workflow_mixin import CTX_TRANSITION
from odoo.exceptions import UserError

EXPORT_STATES = [
    ('to_export', 'À exporter'),
    ('in_batch', 'Dans un lot d’export'),
    ('exported', 'Exportée'),
    ('rejected', 'Rejetée par la comptabilité'),
]

# Pièces transmises à la comptabilité : factures et avoirs clients (toujours), factures fournisseurs et règlements
# (sur option du lot d'export).
CUSTOMER_TYPES = ('out_invoice', 'out_refund')
VENDOR_TYPES = ('in_invoice', 'in_refund')


class AccountMove(models.Model):
    _inherit = 'account.move'

    telecom_project_id = fields.Many2one(
        'project.project', string='Affaire', compute='_compute_telecom_project_id', store=True, index=True,
        help='Affaire de la facture, déduite de ses lignes (production, commande client ou commande d’achat).')
    telecom_agency_id = fields.Many2one(related='telecom_project_id.agency_id', store=True, index=True,
                                        string='Agence')
    telecom_production_ids = fields.Many2many(
        'telecom.production', string='Productions facturées', compute='_compute_telecom_production_ids')
    telecom_export_line_ids = fields.One2many('telecom.accounting.export.line', 'move_id',
                                              string='Exports comptables', readonly=True)
    telecom_export_state = fields.Selection(
        EXPORT_STATES, string='Export comptable', compute='_compute_telecom_export_state', store=True, index=True)

    # --- Calculs ------------------------------------------------------------------------------

    def _telecom_line_project(self, line):
        """Affaire portée par une ligne de facture (étendu pour les lignes d'achat)."""
        production_line = line.sudo().telecom_production_line_ids[:1]
        if production_line:
            return production_line.production_id.project_id
        project = line.sale_line_ids.order_id.project_id[:1]
        return project if project.telecom_affair_type else self.env['project.project']

    @api.depends('invoice_line_ids.telecom_production_line_ids', 'invoice_line_ids.sale_line_ids')
    def _compute_telecom_project_id(self):
        for move in self:
            projects = self.env['project.project']
            for line in move.invoice_line_ids:
                projects |= move._telecom_line_project(line)
            move.telecom_project_id = projects[:1] if len(projects) == 1 else False

    def _compute_telecom_production_ids(self):
        for move in self:
            move.telecom_production_ids = move.invoice_line_ids.sudo().telecom_production_line_ids.production_id

    @api.depends('state', 'move_type', 'telecom_export_line_ids.state')
    def _compute_telecom_export_state(self):
        for move in self:
            states = set(move.telecom_export_line_ids.mapped('state'))
            if 'exported' in states:
                move.telecom_export_state = 'exported'
            elif 'included' in states:
                move.telecom_export_state = 'in_batch'
            elif move.state != 'posted' or not move._telecom_is_exportable():
                move.telecom_export_state = False
            elif 'rejected' in states:
                move.telecom_export_state = 'rejected'
            else:
                move.telecom_export_state = 'to_export'

    def _telecom_is_exportable(self):
        self.ensure_one()
        return self.move_type in CUSTOMER_TYPES + VENDOR_TYPES or bool(self.origin_payment_id)

    # --- Règles -------------------------------------------------------------------------------

    def _telecom_check_production_invoicing(self):
        """RG-08 / RG-47 : une prestation d'affaire ne se facture que depuis une production éligible (hors acompte)."""
        for move in self.filtered(lambda m: m.move_type == 'out_invoice'):
            for line in move.invoice_line_ids.filtered(lambda line: line.display_type == 'product'):
                if line.is_downpayment or line.sudo().telecom_production_line_ids:
                    continue
                project = move.telecom_project_id or line.sale_line_ids.order_id.project_id[:1]
                if project.telecom_affair_type:
                    raise UserError(self.env._(
                        '%(move)s : la ligne « %(line)s » porte sur l’affaire %(affair)s. Les prestations d’une '
                        'affaire se facturent depuis sa production éligible (bouton « Facturer la production »), '
                        'jamais directement depuis la commande.',
                        move=move.display_name, line=line.name or line.product_id.display_name,
                        affair=project.display_name))

    def _post(self, soft=True):
        self._telecom_check_production_invoicing()
        posted = super()._post(soft=soft)
        posted._telecom_mark_productions_invoiced()
        return posted

    def _telecom_mark_productions_invoiced(self):
        """Une déclaration passe « facturée » quand toutes ses prestations validées sont sur des factures validées."""
        productions = self.filtered(lambda m: m.move_type == 'out_invoice').invoice_line_ids.sudo() \
            .telecom_production_line_ids.production_id
        for production in productions.filtered(lambda p: p.state == 'billable'):
            lines = production.line_ids.filtered('qty_validated')
            if all(line.invoice_line_id.parent_state == 'posted' for line in lines):
                invoices = ', '.join(lines.invoice_line_id.move_id.mapped('name'))
                production.telecom_set_state('invoiced', comment=invoices)

    def _check_draftable(self):
        super()._check_draftable()
        for move in self:
            if move.telecom_export_state in ('in_batch', 'exported'):
                raise UserError(self.env._(
                    '%(move)s a été transmise à la comptabilité : elle ne se modifie plus (avoir ou écriture de '
                    'correction).', move=move.display_name))
            if move.state == 'posted' and move.move_type == 'out_invoice' \
                    and move.invoice_line_ids.sudo().telecom_production_line_ids:
                raise UserError(self.env._(
                    '%(move)s facture de la production : elle ne repasse pas en brouillon. Corriger par un avoir.',
                    move=move.display_name))

    def _telecom_release_production(self):
        """Facture en brouillon supprimée ou annulée : ses productions redeviennent facturables."""
        production_lines = self.invoice_line_ids.sudo().telecom_production_line_ids
        if production_lines:
            production_lines.with_context(**{CTX_TRANSITION: True}).write({'invoice_line_id': False})

    def button_cancel(self):
        self.filtered(lambda m: m.state == 'draft')._telecom_release_production()
        return super().button_cancel()

    def unlink(self):
        self._telecom_release_production()
        return super().unlink()

    # --- Navigation ---------------------------------------------------------------------------

    def action_telecom_open_productions(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Productions facturées'),
            'res_model': 'telecom.production',
            'view_mode': 'list,form',
            'domain': [('id', 'in', self.telecom_production_ids.ids)],
        }
