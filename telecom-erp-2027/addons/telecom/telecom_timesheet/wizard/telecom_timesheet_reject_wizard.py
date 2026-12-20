from odoo import fields, models


class TelecomTimesheetRejectWizard(models.TransientModel):
    _name = 'telecom.timesheet.reject.wizard'
    _description = 'Refus de lignes de temps'

    line_ids = fields.Many2many('account.analytic.line', string='Lignes', required=True)
    comment = fields.Text(string='Motif', required=True)

    def action_confirm(self):
        self.ensure_one()
        self.line_ids._telecom_reject(self.comment)
        return {'type': 'ir.actions.act_window_close'}
