from odoo import api, fields, models
from odoo.addons.telecom_core.models.telecom_workflow_mixin import CTX_TRANSITION
from odoo.exceptions import AccessError, UserError, ValidationError

DOCUMENT_STATES = [
    ('current', 'En vigueur'),
    ('superseded', 'Remplacé'),
]

# Champs modifiables d'un document en vigueur ; le fichier et les rattachements se changent par une nouvelle version.
EDITABLE_FIELDS = {'name', 'date', 'note'}
# Les versions se reprennent du document précédent.
VERSION_FIELDS = ('type_id', 'project_id', 'site_id', 'task_id', 'production_id')


class TelecomDocument(models.Model):
    """Document technique ou justificatif d'une affaire, versionné.

    Un fichier déposé n'est jamais modifié : on dépose une nouvelle version, l'ancienne passe « remplacée » et reste
    consultable. Les justificatifs d'une déclaration validée (ou au-delà) sont figés.
    """
    _name = 'telecom.document'
    _inherit = ['telecom.audit.mixin']
    _description = 'Document'
    _order = 'date desc, id desc'

    _telecom_audit_fields = ('name', 'date', 'state')

    name = fields.Char(string='Titre', required=True)
    type_id = fields.Many2one('telecom.document.type', string='Type', required=True, index=True,
                              ondelete='restrict')
    type_scope = fields.Selection(related='type_id.scope', string='Rattachement')
    type_description = fields.Text(related='type_id.description', string='Consignes')
    project_id = fields.Many2one('project.project', string='Affaire', required=True, index=True, ondelete='restrict',
                                 domain="[('telecom_affair_type', '!=', False)]")
    agency_id = fields.Many2one(related='project_id.agency_id', store=True, index=True, string='Agence')
    cost_center_id = fields.Many2one(related='project_id.cost_center_id', store=True, string='Centre de coûts')
    company_id = fields.Many2one(related='project_id.company_id', store=True, string='Société')
    site_id = fields.Many2one('telecom.project.site', string='Site', index=True, ondelete='restrict',
                              domain="[('project_id', '=', project_id)]")
    task_id = fields.Many2one('project.task', string='Intervention', index=True, ondelete='restrict',
                              domain="[('project_id', '=', project_id), ('telecom_is_intervention', '=', True)]")
    production_id = fields.Many2one('telecom.production', string='Déclaration de production', index=True,
                                    ondelete='restrict', domain="[('project_id', '=', project_id)]")
    file = fields.Binary(string='Fichier', attachment=True, required=True)
    file_name = fields.Char(string='Nom du fichier')
    date = fields.Date(string='Date du document', required=True, default=fields.Date.context_today)
    version = fields.Integer(string='Version', default=1, readonly=True, copy=False)
    previous_id = fields.Many2one('telecom.document', string='Version précédente', readonly=True, index=True,
                                  ondelete='restrict', copy=False)
    next_id = fields.Many2one('telecom.document', string='Remplacé par', readonly=True, copy=False)
    state = fields.Selection(DOCUMENT_STATES, string='État', default='current', required=True, readonly=True,
                             copy=False, index=True)
    note = fields.Text(string='Commentaire')

    @api.depends('name', 'version')
    def _compute_display_name(self):
        for document in self:
            document.display_name = (f'{document.name} (v{document.version})' if document.version > 1
                                     else document.name or '')

    # --- Contrôles ----------------------------------------------------------------------------

    @api.constrains('project_id', 'site_id', 'task_id', 'production_id', 'type_id')
    def _check_links(self):
        for document in self.sudo():
            project = document.project_id
            if not project.telecom_affair_type:
                raise ValidationError(self.env._('Un document se rattache à une affaire.'))
            for record in (document.site_id, document.task_id, document.production_id):
                if record and record.project_id != project:
                    raise ValidationError(self.env._(
                        '%(record)s n’appartient pas à l’affaire %(affair)s.',
                        record=record.display_name, affair=project.display_name))
            scope = document.type_id.scope
            if scope == 'site' and not document.site_id:
                raise ValidationError(self.env._(
                    'Un document « %(type)s » se rattache à un site.', type=document.type_id.name))
            if scope == 'production' and not document.production_id:
                raise ValidationError(self.env._(
                    'Un document « %(type)s » se rattache à une déclaration de production.',
                    type=document.type_id.name))

    def _telecom_check_production_open(self, productions):
        for production in productions.sudo():
            if production.state in production._telecom_locked_states:
                raise UserError(self.env._(
                    '%(prod)s est à l’état « %(state)s » : ses justificatifs sont figés.',
                    prod=production.display_name, state=production._telecom_state_label(production.state)))

    # --- CRUD ---------------------------------------------------------------------------------

    @api.model_create_multi
    def create(self, vals_list):
        Production = self.env['telecom.production']
        for vals in vals_list:
            # La version précédente peut venir du contexte (bouton « Nouvelle version »).
            vals.setdefault('previous_id', self.env.context.get('default_previous_id'))
            previous = self.browse(vals.get('previous_id') or [])
            if previous:
                if previous.state != 'current':
                    raise UserError(self.env._(
                        '%(doc)s a déjà été remplacé : partir de la version en vigueur.', doc=previous.display_name))
                for fname in VERSION_FIELDS:
                    vals[fname] = previous[fname].id
                vals['version'] = previous.version + 1
                vals.setdefault('name', previous.name)
            elif vals.get('production_id'):
                # Repris de la déclaration : affaire, et site / intervention s'ils ne sont pas indiqués.
                production = Production.browse(vals['production_id'])
                vals.setdefault('project_id', production.project_id.id)
                for fname in ('site_id', 'task_id'):
                    if not vals.get(fname) and production[fname]:
                        vals[fname] = production[fname].id
            if not vals.get('name') and vals.get('file_name'):
                vals['name'] = vals['file_name']
            if vals.get('production_id'):
                self._telecom_check_production_open(Production.browse(vals['production_id']))
        documents = super().create(vals_list)
        for document in documents.filtered('previous_id'):
            document.previous_id.with_context(**{CTX_TRANSITION: True}).write(
                {'state': 'superseded', 'next_id': document.id})
        return documents

    def write(self, vals):
        if not self.env.context.get(CTX_TRANSITION):
            forbidden = set(vals) - EDITABLE_FIELDS
            if forbidden:
                raise UserError(self.env._(
                    'Le fichier et les rattachements d’un document ne se modifient pas : déposer une nouvelle '
                    'version.'))
            if set(vals) - {'note'}:
                for document in self:
                    if document.state != 'current':
                        raise UserError(self.env._(
                            '%(doc)s a été remplacé : il n’est plus modifiable.', doc=document.display_name))
                self._telecom_check_production_open(self.production_id)
        return super().write(vals)

    def unlink(self):
        is_manager = self.env.user.has_group('telecom_core.group_telecom_project_manager')
        for document in self:
            if document.state != 'current':
                raise UserError(self.env._(
                    '%(doc)s est une version remplacée : elle est conservée dans l’historique.',
                    doc=document.display_name))
            if not is_manager and document.create_uid != self.env.user:
                raise AccessError(self.env._(
                    'Seul l’auteur d’un document ou un responsable d’affaires peut le supprimer.'))
        self._telecom_check_production_open(self.production_id)
        previous = self.previous_id
        result = super().unlink()
        # La version précédente redevient la version en vigueur.
        previous.with_context(**{CTX_TRANSITION: True}).write({'state': 'current', 'next_id': False})
        return result

    # --- Actions ------------------------------------------------------------------------------

    def action_new_version(self):
        self.ensure_one()
        if self.state != 'current':
            raise UserError(self.env._('Partir de la version en vigueur du document.'))
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Nouvelle version'),
            'res_model': 'telecom.document',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_previous_id': self.id,
                'default_name': self.name,
                **{f'default_{fname}': self[fname].id for fname in VERSION_FIELDS},
            },
        }

    def action_open_versions(self):
        self.ensure_one()
        chain = self
        while chain[-1:].previous_id:
            chain |= chain[-1].previous_id
        document = self
        while document.next_id:
            document = document.next_id
            chain |= document
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Versions'),
            'res_model': 'telecom.document',
            'view_mode': 'list,form',
            'domain': [('id', 'in', chain.ids)],
            'context': {'create': False},
        }
