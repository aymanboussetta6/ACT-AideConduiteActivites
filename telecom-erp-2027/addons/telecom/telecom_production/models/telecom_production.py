from odoo import Command, api, fields, models
from odoo.addons.telecom_core.models.telecom_workflow_mixin import CTX_TRANSITION
from odoo.exceptions import AccessError, UserError, ValidationError

PRODUCTION_STATES = [
    ('draft', 'Brouillon'),
    ('declared', 'Déclarée'),
    ('in_review', 'En contrôle'),
    ('to_correct', 'À corriger'),
    ('validated', 'Validée en interne'),
    ('submitted', 'Transmise au client'),
    ('accepted', 'Acceptée par le client'),
    ('rejected', 'Rejetée par le client'),
    ('billable', 'Éligible à facturation'),
    ('invoiced', 'Facturée'),
    ('cancelled', 'Annulée'),
]

# États où la production compte comme acceptée par le client.
ACCEPTED_STATES = ('accepted', 'billable', 'invoiced')
# États en cours de validation (déclarée mais pas encore acceptée ni rejetée).
PENDING_STATES = ('declared', 'in_review', 'to_correct', 'validated', 'submitted')

FINANCE_GROUPS = 'telecom_core.group_telecom_project_manager,telecom_core.group_telecom_finance'


class TelecomProduction(models.Model):
    """Déclaration de production : ce qui a été réalisé sur une affaire, quantifié en prestations du BPU.

    Le contrôle interne fixe les quantités validées ; le client accepte ou rejette ; seule une production acceptée
    devient éligible à facturation (RG-08), et une production facturée est verrouillée (RG-09).
    """
    _name = 'telecom.production'
    _inherit = ['telecom.reference.mixin', 'telecom.workflow.mixin']
    _description = 'Déclaration de production'
    _order = 'date desc, id desc'
    _rec_name = 'reference'

    _telecom_sequence_code = 'telecom.production'
    _telecom_sequence_date_field = 'date'
    _telecom_audit_fields = ('project_id', 'site_id', 'task_id', 'order_id', 'date', 'team_id')
    _telecom_state_transitions = {
        'draft': ('declared', 'cancelled'),
        'declared': ('in_review', 'draft'),
        'in_review': ('validated', 'to_correct'),
        'to_correct': ('declared', 'cancelled'),
        'validated': ('submitted', 'to_correct'),
        'submitted': ('accepted', 'rejected'),
        'rejected': ('to_correct', 'cancelled'),
        'accepted': ('billable',),
        'billable': ('invoiced',),
    }
    _telecom_initial_states = ('draft',)
    _telecom_locked_states = ('validated', 'submitted', 'accepted', 'rejected', 'billable', 'invoiced', 'cancelled')
    _telecom_locked_writable_fields = ('note',)
    _telecom_deletable_states = ('draft',)

    project_id = fields.Many2one('project.project', string='Affaire', required=True, index=True, ondelete='restrict',
                                 domain="[('telecom_affair_type', '!=', False), "
                                        "('telecom_state', 'in', ['in_progress', 'done'])]")
    agency_id = fields.Many2one(related='project_id.agency_id', store=True, index=True, string='Agence')
    cost_center_id = fields.Many2one(related='project_id.cost_center_id', store=True, string='Centre de coûts')
    partner_id = fields.Many2one(related='project_id.partner_id', string='Client')
    operator_id = fields.Many2one(related='project_id.telecom_operator_id', string='Opérateur')
    order_id = fields.Many2one('sale.order', string='Commande client', index=True, ondelete='restrict',
                               domain="[('project_id', '=', project_id), ('state', '=', 'sale')]",
                               groups=FINANCE_GROUPS)
    site_id = fields.Many2one('telecom.project.site', string='Site', index=True, ondelete='restrict',
                              domain="[('project_id', '=', project_id)]")
    task_id = fields.Many2one('project.task', string='Intervention', index=True, ondelete='restrict',
                              domain="[('project_id', '=', project_id), ('telecom_is_intervention', '=', True)]")
    team_id = fields.Many2one('telecom.team', string='Équipe', index=True)
    date = fields.Date(string='Date de réalisation', required=True, default=fields.Date.context_today)
    declared_by_id = fields.Many2one('res.users', string='Déclarée par', readonly=True, copy=False)
    declaration_date = fields.Datetime(string='Date de déclaration', readonly=True, copy=False)
    validated_by_id = fields.Many2one('res.users', string='Validée par', readonly=True, copy=False)
    validation_date = fields.Datetime(string='Date de validation', readonly=True, copy=False)
    submission_date = fields.Date(string='Transmise au client le', readonly=True, copy=False)
    acceptance_date = fields.Date(string='Acceptée le', readonly=True, copy=False)
    acceptance_ref = fields.Char(string='Référence d’acceptation', readonly=True, copy=False,
                                 help="Référence de l'acceptation chez le client (bon, courriel, PV…).")
    acceptance_proof = fields.Binary(string='Preuve d’acceptation', attachment=True, readonly=True, copy=False)
    acceptance_proof_name = fields.Char(string='Nom du fichier de preuve', readonly=True, copy=False)
    state = fields.Selection(PRODUCTION_STATES, string='État', default='draft', required=True, readonly=True,
                             copy=False, index=True)
    line_ids = fields.One2many('telecom.production.line', 'production_id', string='Prestations réalisées', copy=True)
    technician_ids = fields.One2many('telecom.production.technician', 'production_id', string='Techniciens',
                                     copy=True)
    rejection_ids = fields.One2many('telecom.production.rejection', 'production_id', string='Rejets', readonly=True)
    rejection_count = fields.Integer(string='Nombre de rejets', compute='_compute_rejection_count')
    company_id = fields.Many2one(related='project_id.company_id', store=True, string='Société')
    currency_id = fields.Many2one(related='company_id.currency_id', string='Devise')
    amount_declared = fields.Monetary(string='Montant déclaré HT', compute='_compute_amounts', store=True,
                                      groups=FINANCE_GROUPS)
    amount_validated = fields.Monetary(string='Montant validé HT', compute='_compute_amounts', store=True,
                                       groups=FINANCE_GROUPS)
    note = fields.Text(string='Commentaire')

    # --- Calculs ------------------------------------------------------------------------------

    @api.depends('line_ids.amount_declared', 'line_ids.amount_validated')
    def _compute_amounts(self):
        for production in self:
            production.amount_declared = sum(production.line_ids.mapped('amount_declared'))
            production.amount_validated = sum(production.line_ids.mapped('amount_validated'))

    def _compute_rejection_count(self):
        for production in self:
            production.rejection_count = len(production.rejection_ids)

    @api.depends('reference', 'project_id')
    def _compute_display_name(self):
        for production in self:
            production.display_name = production.reference or self.env._('Nouvelle déclaration')

    # --- Règles -------------------------------------------------------------------------------

    @api.constrains('project_id', 'site_id', 'task_id', 'team_id')
    def _check_consistency(self):
        for production in self:
            project = production.project_id
            if not project.telecom_affair_type:
                raise ValidationError(self.env._('Une production se déclare sur une affaire.'))
            if production.site_id and production.site_id.project_id != project:
                raise ValidationError(self.env._(
                    "%(prod)s : le site n'appartient pas à l'affaire.", prod=production.display_name))
            if production.task_id and production.task_id.project_id != project:
                raise ValidationError(self.env._(
                    "%(prod)s : l'intervention n'appartient pas à l'affaire.", prod=production.display_name))

    @api.constrains('order_id', 'project_id')
    def _check_order(self):
        for production in self.sudo():
            order = production.order_id
            if order and (order.project_id != production.project_id or order.state != 'sale'):
                raise ValidationError(self.env._(
                    "%(prod)s : la commande doit être une commande confirmée de l'affaire.",
                    prod=production.display_name))

    def _telecom_check_group(self, xmlid, action):
        if not self.env.su and not self.env.user.has_group(xmlid):
            raise AccessError(self.env._("Vous n'avez pas le droit de %(action)s une production.", action=action))

    # --- Création -----------------------------------------------------------------------------

    @api.model_create_multi
    def create(self, vals_list):
        Task = self.env['project.task']
        Project = self.env['project.project']
        for vals in vals_list:
            project = Project.browse(vals.get('project_id'))
            if project.telecom_state in ('closed', 'cancelled'):
                raise UserError(self.env._(
                    "L'affaire %(affair)s est clôturée ou annulée : aucune production ne peut y être déclarée.",
                    affair=project.display_name))
            task = Task.browse(vals.get('task_id')) if vals.get('task_id') else Task
            if task:
                # Le formulaire envoie aussi les champs vides : on complète ce qui n'est pas renseigné.
                for fname, value in (('site_id', task.telecom_site_id), ('team_id', task.telecom_team_id)):
                    if not vals.get(fname) and value:
                        vals[fname] = value.id
                if not vals.get('technician_ids'):
                    vals['technician_ids'] = [Command.create({'employee_id': e.id})
                                              for e in self._telecom_task_employees(task)]
        return super().create(vals_list)

    @api.model
    def _telecom_task_employees(self, task):
        return task.telecom_technician_id | task.telecom_team_id.member_ids

    @api.onchange('task_id')
    def _onchange_task_id(self):
        task = self.task_id
        if not task:
            return
        self.site_id = self.site_id or task.telecom_site_id
        self.team_id = self.team_id or task.telecom_team_id
        if not self.technician_ids:
            self.technician_ids = [Command.create({'employee_id': e.id}) for e in self._telecom_task_employees(task)]

    def write(self, vals):
        if 'project_id' in vals and self.filtered(lambda p: p.state != 'draft'):
            raise UserError(self.env._("L'affaire d'une déclaration ne se change qu'en brouillon."))
        if set(vals) == {'order_id'} and self and all(p.state == 'accepted' for p in self):
            # Production acceptée : la commande peut encore être précisée avant de la rendre facturable.
            return super(TelecomProduction, self.with_context(**{CTX_TRANSITION: True})).write(vals)
        return super().write(vals)

    # --- Workflow -----------------------------------------------------------------------------

    def _telecom_validation_errors(self):
        """Contrôles avant la validation interne (étendu par telecom_document : justificatifs requis)."""
        self.ensure_one()
        errors = []
        if not any(line.qty_validated for line in self.line_ids):
            errors.append(self.env._('aucune quantité validée'))
        return errors

    def action_declare(self):
        for production in self:
            if not production.line_ids:
                raise UserError(self.env._('%(prod)s : aucune prestation déclarée.', prod=production.display_name))
            if production.project_id.telecom_state not in ('in_progress', 'done'):
                raise UserError(self.env._(
                    "%(prod)s : l'affaire %(affair)s n'est pas en cours.",
                    prod=production.display_name, affair=production.project_id.display_name))
            unpriced = production.line_ids.sudo().filtered(lambda line: not line.price_unit)
            if unpriced:
                raise UserError(self.env._(
                    '%(prod)s : la prestation %(service)s n’a pas de prix (absente du BPU de l’affaire). '
                    'Un responsable doit saisir le prix avant la déclaration.',
                    prod=production.display_name, service=unpriced[0].service_id.display_name))
        self.telecom_set_state('declared')
        self.with_context(**{CTX_TRANSITION: True}).write({
            'declared_by_id': self.env.uid, 'declaration_date': fields.Datetime.now()})
        return True

    def action_back_to_draft(self):
        self.telecom_set_state('draft')
        return True

    def action_start_review(self):
        self._telecom_check_group('telecom_core.group_telecom_project_manager', 'contrôler')
        self.telecom_set_state('in_review')
        # Par défaut, le contrôle valide ce qui a été déclaré ; il corrige ligne par ligne si besoin.
        for line in self.line_ids:
            line.qty_validated = line.qty_declared
        return True

    def action_validate(self):
        self._telecom_check_group('telecom_core.group_telecom_project_manager', 'valider')
        for production in self:
            errors = production._telecom_validation_errors()
            if errors:
                raise UserError(self.env._(
                    '%(prod)s ne peut pas être validée : %(errors)s.',
                    prod=production.display_name, errors=' ; '.join(errors)))
        self.telecom_set_state('validated')
        self.with_context(**{CTX_TRANSITION: True}).write({
            'validated_by_id': self.env.uid, 'validation_date': fields.Datetime.now()})
        return True

    def action_submit(self):
        self._telecom_check_group('telecom_core.group_telecom_project_manager', 'transmettre')
        self.telecom_set_state('submitted')
        self.with_context(**{CTX_TRANSITION: True}).write({'submission_date': fields.Date.context_today(self)})
        return True

    def _telecom_accept(self, date, reference=None, proof=None, proof_name=None, comment=None):
        self._telecom_check_group('telecom_core.group_telecom_project_manager', 'enregistrer l’acceptation d’')
        if not reference and not proof:
            raise UserError(self.env._(
                "L'acceptation du client doit être justifiée : référence (bon, courriel, PV) ou pièce jointe."))
        self.telecom_set_state('accepted', comment=comment or reference)
        self.with_context(**{CTX_TRANSITION: True}).write({
            'acceptance_date': date,
            'acceptance_ref': reference,
            'acceptance_proof': proof,
            'acceptance_proof_name': proof_name,
        })
        return True

    def _telecom_reject(self, origin, reason, comment):
        """Rejet interne (retour « à corriger ») ou rejet du client, motivé et historisé."""
        self._telecom_check_group('telecom_core.group_telecom_project_manager', 'rejeter')
        if not comment:
            raise UserError(self.env._('Un rejet doit être commenté.'))
        new_state = 'to_correct' if origin == 'internal' else 'rejected'
        self.telecom_set_state(new_state, comment=f'{reason.name} : {comment}')
        self._telecom_reset_validated()
        self.env['telecom.production.rejection'].sudo().create([{
            'production_id': production.id,
            'origin': origin,
            'reason_id': reason.id,
            'comment': comment,
        } for production in self])
        return True

    def action_to_correct(self):
        """Production rejetée par le client : reprise en correction."""
        self._telecom_check_group('telecom_core.group_telecom_project_manager', 'reprendre')
        self.telecom_set_state('to_correct')
        self._telecom_reset_validated()
        return True

    def _telecom_reset_validated(self):
        """Retour en correction : les quantités validées repartent de zéro et seront recontrôlées.
        Les valeurs précédentes restent dans le journal d'audit des lignes."""
        self.line_ids.with_context(**{CTX_TRANSITION: True}).filtered('qty_validated').write({'qty_validated': 0.0})

    def action_make_billable(self):
        self._telecom_check_group('telecom_core.group_telecom_project_manager', 'rendre facturable')
        for production in self.sudo():
            if not production.order_id:
                raise UserError(self.env._(
                    '%(prod)s : indiquer la commande client avant de rendre la production facturable.',
                    prod=production.display_name))
        self.telecom_set_state('billable')
        return True

    def action_cancel(self):
        self._telecom_check_group('telecom_core.group_telecom_project_manager', 'annuler')
        self.telecom_set_state('cancelled')
        return True

    def _action_open_wizard(self, model, name, context=None):
        return {
            'type': 'ir.actions.act_window',
            'name': name,
            'res_model': model,
            'view_mode': 'form',
            'target': 'new',
            'context': dict(context or {}, default_production_ids=self.ids),
        }

    def action_open_reject_internal(self):
        return self._action_open_wizard('telecom.production.reject.wizard', self.env._('Renvoyer en correction'),
                                        {'default_origin': 'internal'})

    def action_open_reject_client(self):
        return self._action_open_wizard('telecom.production.reject.wizard', self.env._('Rejet du client'),
                                        {'default_origin': 'client'})

    def action_open_accept(self):
        return self._action_open_wizard('telecom.production.accept.wizard', self.env._('Acceptation du client'))
