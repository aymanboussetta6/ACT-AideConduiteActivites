import base64
import csv
import io

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_compare

from .account_move import CUSTOMER_TYPES, VENDOR_TYPES

EXPORT_FORMATS = [
    ('fec', 'FEC – fichier des écritures comptables (format légal français)'),
]

# Colonnes du FEC (article A47 A-1 du livre des procédures fiscales), dans l'ordre légal.
FEC_HEADER = [
    'JournalCode', 'JournalLib', 'EcritureNum', 'EcritureDate', 'CompteNum', 'CompteLib', 'CompAuxNum',
    'CompAuxLib', 'PieceRef', 'PieceDate', 'EcritureLib', 'Debit', 'Credit', 'EcritureLet', 'DateLet',
    'ValidDate', 'Montantdevise', 'Idevise',
]

LINE_STATES = [
    ('included', 'Dans le lot'),
    ('exported', 'Exportée'),
    ('rejected', 'Rejetée par la comptabilité'),
    ('cancelled', 'Lot annulé'),
]


class TelecomAccountingExport(models.Model):
    """Lot d'export vers le logiciel comptable, qui reste la comptabilité de référence (RG-19).

    Une pièce n'est que dans un lot à la fois et n'est exportée qu'une fois ; le lot est contrôlé par ses totaux
    (rapprochement avec le compte rendu d'import de la comptabilité) ; une pièce rejetée par la comptabilité est
    corrigée puis reprise dans un nouveau lot.
    """
    _name = 'telecom.accounting.export'
    _inherit = ['telecom.reference.mixin', 'telecom.workflow.mixin']
    _description = 'Export comptable'
    _order = 'id desc'
    _rec_name = 'reference'

    _telecom_sequence_code = 'telecom.accounting.export'
    _telecom_audit_fields = ('date_to', 'include_vendor_bills', 'include_payments', 'reported_move_count',
                             'reported_total')
    _telecom_state_transitions = {
        'draft': ('generated', 'cancelled'),
        'generated': ('done', 'cancelled'),
    }
    _telecom_locked_states = ('generated', 'done', 'cancelled')
    _telecom_locked_writable_fields = ('note', 'reported_move_count', 'reported_total')
    _telecom_deletable_states = ('draft',)

    company_id = fields.Many2one('res.company', string='Société', required=True, default=lambda s: s.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id')
    date_to = fields.Date(string='Pièces jusqu’au', required=True, default=fields.Date.context_today)
    export_format = fields.Selection(EXPORT_FORMATS, string='Format', required=True, default='fec')
    include_vendor_bills = fields.Boolean(string='Factures fournisseurs')
    include_payments = fields.Boolean(string='Règlements')
    state = fields.Selection([
        ('draft', 'Brouillon'),
        ('generated', 'Fichier généré'),
        ('done', 'Intégré en comptabilité'),
        ('cancelled', 'Annulé'),
    ], string='État', default='draft', required=True, readonly=True, copy=False, index=True)
    line_ids = fields.One2many('telecom.accounting.export.line', 'export_id', string='Pièces')
    file = fields.Binary(string='Fichier', attachment=True, readonly=True, copy=False)
    file_name = fields.Char(string='Nom du fichier', readonly=True, copy=False)
    generated_by_id = fields.Many2one('res.users', string='Généré par', readonly=True, copy=False)
    generation_date = fields.Datetime(string='Généré le', readonly=True, copy=False)
    move_count = fields.Integer(string='Nombre de pièces', compute='_compute_totals', store=True)
    total_debit = fields.Monetary(string='Total débit', compute='_compute_totals', store=True)
    total_credit = fields.Monetary(string='Total crédit', compute='_compute_totals', store=True)
    reported_move_count = fields.Integer(string='Pièces intégrées (comptabilité)',
                                         help='Nombre de pièces annoncé par le compte rendu d’import du logiciel '
                                              'comptable.')
    reported_total = fields.Monetary(string='Total intégré (comptabilité)',
                                     help='Total des débits annoncé par le compte rendu d’import.')
    reconciliation_gap = fields.Monetary(string='Écart de rapprochement', compute='_compute_reconciliation')
    is_reconciled = fields.Boolean(string='Rapproché', compute='_compute_reconciliation')
    note = fields.Text(string='Commentaire')

    @api.depends('line_ids.state', 'line_ids.debit', 'line_ids.credit')
    def _compute_totals(self):
        for export in self:
            lines = export.line_ids.filtered(lambda line: line.state in ('included', 'exported'))
            export.move_count = len(lines)
            export.total_debit = sum(lines.mapped('debit'))
            export.total_credit = sum(lines.mapped('credit'))

    @api.depends('total_debit', 'move_count', 'reported_total', 'reported_move_count')
    def _compute_reconciliation(self):
        for export in self:
            export.reconciliation_gap = export.reported_total - export.total_debit
            export.is_reconciled = (export.reported_move_count == export.move_count and float_compare(
                export.reported_total, export.total_debit, precision_rounding=export.currency_id.rounding) == 0)

    # --- Sélection des pièces -----------------------------------------------------------------

    def _eligible_moves_domain(self):
        self.ensure_one()
        types = list(CUSTOMER_TYPES)
        if self.include_vendor_bills:
            types += list(VENDOR_TYPES)
        type_domain = [('move_type', 'in', types)]
        if self.include_payments:
            type_domain = ['|', ('origin_payment_id', '!=', False)] + type_domain
        return [('company_id', '=', self.company_id.id), ('state', '=', 'posted'), ('date', '<=', self.date_to),
                ('telecom_export_state', 'in', ('to_export', 'rejected'))] + type_domain

    def action_load_moves(self):
        for export in self:
            if export.state != 'draft':
                raise UserError(self.env._('Les pièces se chargent sur un lot en brouillon.'))
            moves = self.env['account.move'].search(export._eligible_moves_domain(), order='date, name, id')
            moves -= export.line_ids.move_id
            self.env['telecom.accounting.export.line'].create([
                {'export_id': export.id, 'move_id': move.id} for move in moves])
        return True

    # --- Génération du fichier ----------------------------------------------------------------

    @staticmethod
    def _fec_clean(value):
        return ' '.join(str(value or '').replace('|', '/').split())

    @staticmethod
    def _fec_amount(value):
        return f'{value:.2f}'.replace('.', ',')

    def _fec_rows(self, moves):
        clean, amount = self._fec_clean, self._fec_amount
        for move in moves.sorted(lambda m: (m.date, m.name, m.id)):
            for line in move.line_ids.sorted('id'):
                if not line.debit and not line.credit:
                    continue
                account = line.account_id
                auxiliary = account.account_type in ('asset_receivable', 'liability_payable') and line.partner_id
                foreign = line.currency_id and line.currency_id != move.company_id.currency_id
                yield [
                    clean(move.journal_id.code), clean(move.journal_id.name), clean(move.name),
                    move.date.strftime('%Y%m%d'), clean(account.code), clean(account.name),
                    clean(auxiliary.ref or auxiliary.id) if auxiliary else '',
                    clean(auxiliary.name) if auxiliary else '',
                    clean(move.ref) or '-', (move.invoice_date or move.date).strftime('%Y%m%d'),
                    clean(line.name or move.ref or move.name), amount(line.debit), amount(line.credit),
                    clean(line.full_reconcile_id.id or ''),
                    line.full_reconcile_id.create_date.strftime('%Y%m%d') if line.full_reconcile_id else '',
                    move.date.strftime('%Y%m%d'),
                    amount(line.amount_currency) if foreign else '', line.currency_id.name if foreign else '',
                ]

    def _generate_fec(self, moves):
        buffer = io.StringIO()
        writer = csv.writer(buffer, delimiter='|', lineterminator='\r\n')
        writer.writerow(FEC_HEADER)
        for row in self._fec_rows(moves):
            writer.writerow(row)
        return buffer.getvalue().encode('utf-8')

    def action_generate(self):
        for export in self:
            lines = export.line_ids.filtered(lambda line: line.state == 'included')
            if not lines:
                raise UserError(self.env._('%(export)s : aucune pièce à exporter.', export=export.display_name))
            if any(line.move_id.state != 'posted' for line in lines):
                raise UserError(self.env._('Seules des pièces validées s’exportent.'))
            content = getattr(export, f'_generate_{export.export_format}')(lines.move_id)
            export.telecom_set_state('generated')
            export.with_context(telecom_workflow_transition=True).write({
                'file': base64.b64encode(content).decode(),
                'file_name': f'{export.reference}_{export.export_format.upper()}.txt',
                'generated_by_id': self.env.uid,
                'generation_date': fields.Datetime.now(),
            })
        return True

    def action_done(self):
        """Compte rendu d'import de la comptabilité saisi : rapprochement des totaux, puis pièces « exportées »."""
        for export in self:
            if not export.is_reconciled:
                raise UserError(self.env._(
                    '%(export)s : le compte rendu de la comptabilité (%(count)s pièces, %(total)s) ne correspond pas '
                    'au lot (%(own_count)s pièces, %(own_total)s). Rejeter les pièces refusées par la comptabilité '
                    'ou corriger le compte rendu.',
                    export=export.display_name, count=export.reported_move_count, total=export.reported_total,
                    own_count=export.move_count, own_total=export.total_debit))
            export.telecom_set_state('done')
            export.line_ids.filtered(lambda line: line.state == 'included').write({'state': 'exported'})
        return True

    def action_cancel(self):
        for export in self:
            export.telecom_set_state('cancelled')
            export.line_ids.filtered(lambda line: line.state == 'included').write({'state': 'cancelled'})
        return True


class TelecomAccountingExportLine(models.Model):
    """Pièce d'un lot d'export : une pièce n'est que dans un lot actif et n'est exportée qu'une fois."""
    _name = 'telecom.accounting.export.line'
    _inherit = ['telecom.audit.mixin']
    _description = 'Pièce d’un export comptable'
    _order = 'export_id desc, id'

    _telecom_audit_fields = ('state', 'rejection_reason')

    export_id = fields.Many2one('telecom.accounting.export', string='Lot', required=True, index=True,
                                ondelete='cascade')
    export_state = fields.Selection(related='export_id.state', string='État du lot')
    move_id = fields.Many2one('account.move', string='Pièce', required=True, index=True, ondelete='restrict')
    move_type = fields.Selection(related='move_id.move_type', string='Type')
    partner_id = fields.Many2one(related='move_id.partner_id', string='Partenaire')
    date = fields.Date(related='move_id.date', string='Date')
    currency_id = fields.Many2one(related='export_id.currency_id')
    debit = fields.Monetary(string='Débit', compute='_compute_amounts', store=True)
    credit = fields.Monetary(string='Crédit', compute='_compute_amounts', store=True)
    state = fields.Selection(LINE_STATES, string='État', default='included', required=True, readonly=True,
                             index=True)
    rejection_reason = fields.Char(string='Motif du rejet', readonly=True)

    _move_single_export = models.UniqueIndex(
        "(move_id) WHERE state IN ('included', 'exported')",
        'Cette pièce est déjà dans un lot d’export ou déjà exportée : pas de double écriture comptable.')

    @api.depends('move_id.line_ids.debit', 'move_id.line_ids.credit')
    def _compute_amounts(self):
        for line in self:
            line.debit = sum(line.move_id.line_ids.mapped('debit'))
            line.credit = sum(line.move_id.line_ids.mapped('credit'))

    @api.model_create_multi
    def create(self, vals_list):
        exports = self.env['telecom.accounting.export'].browse([vals['export_id'] for vals in vals_list])
        if exports.filtered(lambda e: e.state != 'draft'):
            raise UserError(self.env._('On n’ajoute des pièces qu’à un lot en brouillon.'))
        # Les rejets ou annulations en attente doivent être en base avant le contrôle d'unicité.
        self.flush_model(['state'])
        return super().create(vals_list)

    def write(self, vals):
        if set(vals) - {'state', 'rejection_reason'}:
            raise UserError(self.env._('Une pièce d’un lot d’export ne se modifie pas.'))
        return super().write(vals)

    def unlink(self):
        if self.filtered(lambda line: line.export_id.state != 'draft'):
            raise UserError(self.env._('Une pièce ne se retire que d’un lot en brouillon.'))
        return super().unlink()

    def action_reject(self, reason):
        """Pièce refusée par le logiciel comptable : elle sort du lot et redevient exportable après correction."""
        if not reason:
            raise UserError(self.env._('Un rejet doit être motivé.'))
        for line in self:
            if line.export_id.state not in ('generated', 'done') or line.state not in ('included', 'exported'):
                raise UserError(self.env._('Seule une pièce d’un lot généré peut être rejetée.'))
        self.write({'state': 'rejected', 'rejection_reason': reason})
        return True

    def action_open_reject_wizard(self):
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Rejet de la comptabilité'),
            'res_model': 'telecom.accounting.reject.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_line_ids': self.ids},
        }
