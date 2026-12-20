from odoo import fields, models


class ProjectProject(models.Model):
    _inherit = 'project.project'

    telecom_document_ids = fields.One2many('telecom.document', 'project_id', string='Documents',
                                           domain=[('state', '=', 'current')])
    telecom_document_count = fields.Integer(string='Nombre de documents', compute='_compute_telecom_document_count')

    def _compute_telecom_document_count(self):
        for project in self:
            project.telecom_document_count = len(project.telecom_document_ids)

    def action_telecom_open_documents(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Documents'),
            'res_model': 'telecom.document',
            'view_mode': 'list,form',
            'domain': [('project_id', '=', self.id)],
            'context': {'default_project_id': self.id, 'search_default_filter_current': 1},
        }
