from odoo import api, models


class AccountMove(models.Model):
    _inherit = 'account.move'

    def _telecom_line_project(self, line):
        project = super()._telecom_line_project(line)
        if not project and line.purchase_line_id:
            project = line.purchase_line_id.order_id.project_id
            if not project.telecom_affair_type:
                project = self.env['project.project']
        return project

    @api.depends('invoice_line_ids.purchase_line_id')
    def _compute_telecom_project_id(self):
        return super()._compute_telecom_project_id()
