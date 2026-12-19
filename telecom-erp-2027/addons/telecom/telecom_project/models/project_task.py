from odoo import api, fields, models
from odoo.exceptions import ValidationError


class ProjectTask(models.Model):
    """Une intervention est une tâche d'affaire : site, technicien ou équipe responsable, date prévue."""
    _name = 'project.task'
    _inherit = ['project.task', 'telecom.audit.mixin']

    _telecom_audit_fields = ('project_id', 'telecom_site_id', 'telecom_technician_id', 'telecom_team_id',
                             'telecom_date_planned')

    telecom_is_affair = fields.Boolean(string="Tâche d'affaire", compute='_compute_telecom_affair',
                                       store=True, index=True)
    telecom_agency_id = fields.Many2one('telecom.agency', string='Agence', compute='_compute_telecom_affair',
                                        store=True, index=True)
    telecom_is_intervention = fields.Boolean(
        string='Intervention', compute='_compute_telecom_is_intervention', store=True, readonly=False,
        precompute=True, index=True,
        help="Coché par défaut pour les tâches d'une affaire : une intervention exige un technicien "
             "ou une équipe responsable.")
    telecom_site_id = fields.Many2one('telecom.project.site', string='Site', index=True, ondelete='restrict',
                                      domain="[('project_id', '=', project_id)]")
    telecom_technician_id = fields.Many2one('hr.employee', string='Technicien responsable', index=True)
    telecom_team_id = fields.Many2one('telecom.team', string='Équipe responsable', index=True)
    telecom_date_planned = fields.Date(string="Date prévue d'intervention")

    @api.depends('project_id.telecom_affair_type', 'project_id.agency_id')
    def _compute_telecom_affair(self):
        for task in self:
            is_affair = bool(task.project_id.telecom_affair_type)
            task.telecom_is_affair = is_affair
            task.telecom_agency_id = task.project_id.agency_id if is_affair else False

    @api.depends('project_id')
    def _compute_telecom_is_intervention(self):
        for task in self:
            task.telecom_is_intervention = bool(task.project_id.telecom_affair_type)

    @api.constrains('telecom_is_intervention', 'telecom_technician_id', 'telecom_team_id', 'telecom_site_id',
                    'project_id')
    def _check_telecom_intervention(self):
        for task in self:
            if task.telecom_site_id and task.telecom_site_id.project_id != task.project_id:
                raise ValidationError(self.env._(
                    "%(task)s : le site %(site)s n'appartient pas à l'affaire de la tâche.",
                    task=task.display_name, site=task.telecom_site_id.display_name))
            if not task.telecom_is_intervention:
                continue
            if not task.project_id.telecom_affair_type:
                raise ValidationError(self.env._(
                    '%(task)s : une intervention doit appartenir à une affaire.', task=task.display_name))
            if not task.telecom_technician_id and not task.telecom_team_id:
                raise ValidationError(self.env._(
                    '%(task)s : une intervention doit avoir un technicien ou une équipe responsable.',
                    task=task.display_name))
