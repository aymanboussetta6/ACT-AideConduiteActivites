from odoo import api, fields, models
from odoo.exceptions import ValidationError

SITE_STATUSES = [
    ('planned', 'À réaliser'),
    ('in_progress', 'En cours'),
    ('done', 'Réalisé'),
    ('cancelled', 'Annulé'),
]


class TelecomProjectSite(models.Model):
    """Site d'intervention (adresse, point technique…) rattaché à une affaire."""
    _name = 'telecom.project.site'
    _inherit = ['telecom.audit.mixin']
    _description = "Site d'affaire"
    _order = 'project_id, code'

    _telecom_audit_fields = ('name', 'code', 'project_id', 'operator_ref', 'status', 'active')

    name = fields.Char(string='Nom', required=True)
    code = fields.Char(string='Code', required=True, help="Code unique du site dans l'affaire.")
    project_id = fields.Many2one('project.project', string='Affaire', required=True, index=True,
                                 ondelete='restrict', domain="[('telecom_affair_type', '!=', False)]")
    agency_id = fields.Many2one(related='project_id.agency_id', store=True, index=True, string='Agence')
    partner_id = fields.Many2one(related='project_id.partner_id', string='Client')
    operator_ref = fields.Char(string='Référence opérateur', help="Identifiant du site chez l'opérateur.")
    street = fields.Char(string='Adresse')
    zip = fields.Char(string='Code postal')
    city = fields.Char(string='Ville')
    latitude = fields.Float(string='Latitude', digits=(10, 7))
    longitude = fields.Float(string='Longitude', digits=(10, 7))
    status = fields.Selection(SITE_STATUSES, string='Avancement', default='planned', required=True)
    task_ids = fields.One2many('project.task', 'telecom_site_id', string='Interventions')
    task_count = fields.Integer(string="Nombre d'interventions", compute='_compute_task_count')
    note = fields.Text(string='Notes')
    active = fields.Boolean(string='Actif', default=True)

    _code_unique = models.Constraint('UNIQUE(project_id, code)', 'Ce code de site existe déjà dans cette affaire.')

    @api.depends('code', 'name')
    def _compute_display_name(self):
        for site in self:
            site.display_name = f'[{site.code}] {site.name}' if site.code else site.name

    def _compute_task_count(self):
        counts = dict(self.env['project.task']._read_group(
            [('telecom_site_id', 'in', self.ids)], ['telecom_site_id'], ['__count']))
        for site in self:
            site.task_count = counts.get(site, 0)

    @api.constrains('project_id', 'latitude', 'longitude')
    def _check_site(self):
        for site in self:
            if not site.project_id.telecom_affair_type:
                raise ValidationError(self.env._('Un site doit être rattaché à une affaire.'))
            if not -90 <= site.latitude <= 90 or not -180 <= site.longitude <= 180:
                raise ValidationError(self.env._('%(site)s : coordonnées GPS invalides.', site=site.display_name))

    @staticmethod
    def _normalize(vals):
        if vals.get('code'):
            vals['code'] = vals['code'].strip().upper()
        return vals

    @api.model_create_multi
    def create(self, vals_list):
        return super().create([self._normalize(vals) for vals in vals_list])

    def write(self, vals):
        result = super().write(self._normalize(vals))
        if 'project_id' in vals:
            self.check_access('write')
        return result

    def action_open_tasks(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Interventions'),
            'res_model': 'project.task',
            'view_mode': 'list,form',
            'domain': [('telecom_site_id', '=', self.id)],
            'context': {'default_project_id': self.project_id.id, 'default_telecom_site_id': self.id},
        }
