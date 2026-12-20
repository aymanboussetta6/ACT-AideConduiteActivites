from odoo import fields, models


class TelecomAccountingRejectWizard(models.TransientModel):
    _name = 'telecom.accounting.reject.wizard'
    _description = 'Rejet de pièces par la comptabilité'

    line_ids = fields.Many2many('telecom.accounting.export.line', 'telecom_accounting_reject_wizard_line_rel',
                                'wizard_id', 'line_id', string='Pièces rejetées', required=True)
    reason = fields.Char(string='Motif du rejet', required=True)

    def action_reject(self):
        self.ensure_one()
        self.line_ids.action_reject(self.reason)
        return {'type': 'ir.actions.act_window_close'}
