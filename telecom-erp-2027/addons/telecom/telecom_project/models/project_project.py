from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

AFFAIR_TYPES = [
    ('client', 'Affaire client'),
    ('internal', 'Affaire interne'),
]

AFFAIR_STATES = [
    ('draft', 'À lancer'),
    ('in_progress', 'En cours'),
    ('on_hold', 'Suspendue'),
    ('done', 'Travaux terminés'),
    ('closed', 'Clôturée'),
    ('cancelled', 'Annulée'),
]

# Champs métier figés quand l'affaire est clôturée ou annulée (les autres champs du projet Odoo,
# abonnés, favoris, statut d'avancement…, restent gérés par Odoo).
AFFAIR_LOCKED_FIELDS = (
    'name', 'partner_id', 'telecom_affair_type', 'agency_id', 'cost_center_id', 'telecom_operator_id',
    'telecom_price_list_id', 'telecom_works_manager_id', 'telecom_client_ref', 'user_id', 'date_start',
    'date', 'allow_billable', 'company_id', 'active',
)


class ProjectProject(models.Model):
    """Une affaire est un projet Odoo dont le type d'affaire est renseigné.

    Les projets sans type d'affaire (projets internes divers) gardent le fonctionnement standard d'Odoo :
    pas de numéro, pas de workflow d'affaire, pas de restriction par agence.
    """
    _name = 'project.project'
    _inherit = ['project.project', 'telecom.reference.mixin', 'telecom.workflow.mixin', 'telecom.agency.mixin']
    _rec_names_search = ['name', 'reference']

    _telecom_sequence_code = 'telecom.affair'
    _telecom_state_field = 'telecom_state'
    _telecom_audit_fields = (
        'name', 'partner_id', 'telecom_affair_type', 'agency_id', 'cost_center_id', 'telecom_operator_id',
        'telecom_price_list_id', 'telecom_works_manager_id', 'telecom_client_ref', 'user_id', 'date_start', 'date',
    )
    _telecom_state_transitions = {
        'draft': ('in_progress', 'cancelled'),
        'in_progress': ('on_hold', 'done'),
        'on_hold': ('in_progress', 'cancelled'),
        'done': ('closed', 'in_progress'),
        'cancelled': ('draft',),
    }
    _telecom_locked_states = ('closed', 'cancelled')
    _telecom_locked_fields = AFFAIR_LOCKED_FIELDS
    _telecom_deletable_states = ('draft',)

    reference = fields.Char(string='N° affaire', default=False)
    telecom_affair_type = fields.Selection(AFFAIR_TYPES, string="Type d'affaire", index=True,
                                           help='Vide : projet standard, hors gestion des affaires.')
    telecom_state = fields.Selection(AFFAIR_STATES, string="État de l'affaire", default='draft', required=True,
                                     readonly=True, copy=False, index=True)
    telecom_client_ref = fields.Char(string='Référence client', help="Référence de l'affaire chez le client.")
    telecom_operator_id = fields.Many2one('res.partner', string='Opérateur', index=True, ondelete='restrict',
                                          domain="[('telecom_is_operator', '=', True)]")
    telecom_works_manager_id = fields.Many2one('res.users', string='Conducteur de travaux', index=True,
                                               domain="[('share', '=', False)]")
    telecom_price_list_id = fields.Many2one(
        'telecom.price.list', string='BPU', index=True, ondelete='restrict',
        compute='_compute_telecom_price_list_id', store=True, readonly=False,
        domain="[('state', '=', 'active'), ('partner_id', 'parent_of', partner_id)]",
        groups='telecom_core.group_telecom_project_manager,telecom_core.group_telecom_finance',
    )
    telecom_site_ids = fields.One2many('telecom.project.site', 'project_id', string='Sites')
    telecom_site_count = fields.Integer(string='Nombre de sites', compute='_compute_telecom_site_count')
    telecom_budget_line_ids = fields.One2many(
        'telecom.project.budget.line', 'project_id', string='Budget de coûts',
        groups='telecom_core.group_telecom_project_manager,telecom_core.group_telecom_finance')

    # --- Indicateurs financiers (réservés aux responsables et au contrôle de gestion) ---------
    telecom_currency_id = fields.Many2one(related='company_id.currency_id', string='Devise société')
    telecom_order_count = fields.Integer(
        string='Commandes confirmées', compute='_compute_telecom_financials', compute_sudo=True,
        groups='telecom_core.group_telecom_project_manager,telecom_core.group_telecom_finance')
    telecom_ordered_amount = fields.Monetary(
        string='Montant commandé HT', currency_field='telecom_currency_id',
        compute='_compute_telecom_financials', compute_sudo=True,
        groups='telecom_core.group_telecom_project_manager,telecom_core.group_telecom_finance')
    telecom_budget_initial = fields.Monetary(
        string='Budget de coûts initial', currency_field='telecom_currency_id',
        compute='_compute_telecom_financials', compute_sudo=True,
        groups='telecom_core.group_telecom_project_manager,telecom_core.group_telecom_finance')
    telecom_budget_current = fields.Monetary(
        string='Budget de coûts révisé', currency_field='telecom_currency_id',
        compute='_compute_telecom_financials', compute_sudo=True,
        groups='telecom_core.group_telecom_project_manager,telecom_core.group_telecom_finance')
    telecom_margin_initial = fields.Monetary(
        string='Marge initiale', currency_field='telecom_currency_id',
        compute='_compute_telecom_financials', compute_sudo=True,
        help='Montant commandé - budget de coûts initial.',
        groups='telecom_core.group_telecom_project_manager,telecom_core.group_telecom_finance')
    telecom_margin_initial_rate = fields.Float(
        string='Taux de marge initiale (%)', compute='_compute_telecom_financials', compute_sudo=True,
        groups='telecom_core.group_telecom_project_manager,telecom_core.group_telecom_finance')
    telecom_margin_current = fields.Monetary(
        string='Marge prévisionnelle (budget révisé)', currency_field='telecom_currency_id',
        compute='_compute_telecom_financials', compute_sudo=True,
        help='Montant commandé - budget de coûts révisé.',
        groups='telecom_core.group_telecom_project_manager,telecom_core.group_telecom_finance')
    telecom_margin_current_rate = fields.Float(
        string='Taux de marge prévisionnelle (%)', compute='_compute_telecom_financials', compute_sudo=True,
        groups='telecom_core.group_telecom_project_manager,telecom_core.group_telecom_finance')
    telecom_margin_limits = fields.Char(
        string='Limites du calcul', compute='_compute_telecom_financials', compute_sudo=True,
        help='Données manquantes qui rendent la marge incomplète (règle : jamais de marge sans ses limites).',
        groups='telecom_core.group_telecom_project_manager,telecom_core.group_telecom_finance')

    # --- Calculs ------------------------------------------------------------------------------

    @api.depends('partner_id', 'telecom_operator_id')
    def _compute_telecom_price_list_id(self):
        PriceList = self.env['telecom.price.list']
        today = fields.Date.context_today(self)
        for project in self:
            current = project.telecom_price_list_id
            if current and current.partner_id == project.partner_id.commercial_partner_id:
                continue
            if not project.telecom_affair_type or not project.partner_id:
                project.telecom_price_list_id = False
                continue
            price_list = PriceList._find_active(project.partner_id, today, project.telecom_operator_id or None)
            project.telecom_price_list_id = price_list or PriceList._find_active(project.partner_id, today)

    def _compute_telecom_site_count(self):
        counts = dict(self.env['telecom.project.site']._read_group(
            [('project_id', 'in', self.ids)], ['project_id'], ['__count']))
        for project in self:
            project.telecom_site_count = counts.get(project, 0)

    @api.depends('telecom_budget_line_ids.initial_amount', 'telecom_budget_line_ids.current_amount')
    def _compute_telecom_financials(self):
        orders_by_project = {}
        projects = self.filtered('id')
        if projects:
            orders = self.env['sale.order'].search([('project_id', 'in', projects.ids), ('state', '=', 'sale')])
            for order in orders:
                orders_by_project.setdefault(order.project_id.id, self.env['sale.order'])
                orders_by_project[order.project_id.id] |= order
        for project in self:
            currency = project.telecom_currency_id or self.env.company.currency_id
            orders = orders_by_project.get(project._origin.id or project.id, self.env['sale.order'])
            ordered = sum(
                order.currency_id._convert(order.amount_untaxed, currency, project.company_id or self.env.company,
                                           fields.Date.to_date(order.date_order))
                for order in orders
            )
            lines = project.telecom_budget_line_ids
            initial = sum(lines.mapped('initial_amount'))
            current = sum(lines.mapped('current_amount'))
            project.telecom_order_count = len(orders)
            project.telecom_ordered_amount = ordered
            project.telecom_budget_initial = initial
            project.telecom_budget_current = current
            project.telecom_margin_initial = ordered - initial
            project.telecom_margin_current = ordered - current
            project.telecom_margin_initial_rate = (ordered - initial) / ordered * 100 if ordered else 0.0
            project.telecom_margin_current_rate = (ordered - current) / ordered * 100 if ordered else 0.0
            limits = []
            if not orders:
                limits.append(self.env._('aucune commande confirmée'))
            if not lines:
                limits.append(self.env._('budget de coûts non saisi'))
            limits += project._telecom_margin_limit_items()
            missing = self._telecom_margin_sources_missing()
            if missing:
                limits.append(self.env._('sources non encore intégrées : %(sources)s', sources=', '.join(missing)))
            project.telecom_margin_limits = ' ; '.join(limits)

    def _telecom_margin_sources_missing(self):
        """Sources de la marge pas encore intégrées : chaque module métier retire la sienne."""
        return [self.env._('production'), self.env._('facturation'), self.env._('pointage'), self.env._('achats')]

    def _telecom_margin_limit_items(self):
        """Limites propres à l'affaire (données provisoires ou manquantes), complétées par les modules métiers."""
        self.ensure_one()
        return []

    @api.depends('reference')
    def _compute_display_name(self):
        super()._compute_display_name()
        for project in self:
            if project.reference:
                project.display_name = f'{project.reference} – {project.display_name}'

    # --- Règles -------------------------------------------------------------------------------

    @api.constrains('telecom_affair_type', 'agency_id', 'cost_center_id', 'partner_id')
    def _check_affair(self):
        for project in self.filtered('telecom_affair_type'):
            if not project.agency_id or not project.cost_center_id:
                raise ValidationError(self.env._(
                    '%(affair)s : une affaire doit avoir une agence et un centre de coûts.',
                    affair=project.display_name))
            if project.telecom_affair_type == 'client' and not project.partner_id:
                raise ValidationError(self.env._(
                    '%(affair)s : une affaire client doit avoir un client.', affair=project.display_name))

    def _telecom_sync_cost_center_analytic(self):
        """Porte le compte analytique du centre de coûts sur l'affaire (plan « Centres de coûts ») : Odoo le reporte
        ensuite sur les pointages et les lignes d'achat de l'affaire (RG-07)."""
        column = self.env['telecom.cost.center']._get_analytic_plan()._column_name()
        if column not in self._fields:
            return
        for project in self.sudo().filtered('telecom_affair_type'):
            account = project.cost_center_id.analytic_account_id
            if project[column] != account:
                project[column] = account

    def _telecom_reference_required(self, vals):
        return bool(vals.get('telecom_affair_type'))

    @api.model_create_multi
    def create(self, vals_list):
        default_type = self.env.context.get('default_telecom_affair_type')
        for vals in vals_list:
            if default_type and 'telecom_affair_type' not in vals:
                vals['telecom_affair_type'] = default_type
            if vals.get('telecom_affair_type'):
                # Pas d'accès portail automatique du client à l'affaire (données internes).
                vals.setdefault('privacy_visibility', 'employees')
            if vals.get('telecom_affair_type') == 'client':
                vals.setdefault('allow_billable', True)
        projects = super().create(vals_list)
        projects._telecom_sync_cost_center_analytic()
        return projects

    def write(self, vals):
        if 'telecom_affair_type' in vals and not vals['telecom_affair_type'] and self.filtered('reference'):
            raise UserError(self.env._(
                "Une affaire numérotée ne peut pas redevenir un projet standard : l'annuler ou l'archiver."))
        if vals.get('telecom_affair_type') == 'client':
            vals.setdefault('allow_billable', True)
        result = super().write(vals)
        if vals.get('telecom_affair_type'):
            for project in self.filtered(lambda p: not p.reference):
                project.reference = self._telecom_next_reference({})
        if {'telecom_affair_type', 'cost_center_id', 'agency_id'} & set(vals):
            self._telecom_sync_cost_center_analytic()
        return result

    def unlink(self):
        # Les accès portail créés par Odoo empêcheraient la suppression d'une affaire « à lancer ».
        self.sudo().collaborator_ids.unlink()
        return super().unlink()

    # --- Actions du workflow --------------------------------------------------------------------

    def _telecom_affairs(self):
        not_affairs = self.filtered(lambda p: not p.telecom_affair_type)
        if not_affairs:
            raise UserError(self.env._('%(project)s n’est pas une affaire.', project=not_affairs[0].display_name))
        return self

    def action_telecom_start(self):
        self._telecom_affairs().telecom_set_state('in_progress')
        return True

    def action_telecom_hold(self):
        self._telecom_affairs().telecom_set_state('on_hold')
        return True

    def action_telecom_done(self):
        self._telecom_affairs().telecom_set_state('done')
        return True

    def action_telecom_close(self):
        self._telecom_affairs().telecom_set_state('closed')
        return True

    def action_telecom_cancel(self):
        self._telecom_affairs().telecom_set_state('cancelled')
        return True

    def action_telecom_reset(self):
        self._telecom_affairs().telecom_set_state('draft')
        return True

    # --- Navigation ---------------------------------------------------------------------------

    def action_telecom_open_sites(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Sites'),
            'res_model': 'telecom.project.site',
            'view_mode': 'list,form',
            'domain': [('project_id', '=', self.id)],
            'context': {'default_project_id': self.id},
        }

    def action_telecom_open_orders(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Commandes'),
            'res_model': 'sale.order',
            'view_mode': 'list,form',
            'domain': [('project_id', '=', self.id)],
            'context': {'default_project_id': self.id, 'default_partner_id': self.partner_id.id},
        }
