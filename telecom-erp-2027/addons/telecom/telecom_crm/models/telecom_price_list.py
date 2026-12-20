from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

PRICE_LIST_STATES = [
    ('draft', 'Brouillon'),
    ('active', 'Actif'),
    ('closed', 'Clos'),
]


class TelecomPriceList(models.Model):
    """Bordereau de prix unitaires (BPU) d'un client, pour un opérateur et un contrat.

    * brouillon : prix modifiables ;
    * actif : prix figés, utilisés sur les devis et commandes dans la période de validité ;
    * clos : historique. Pour changer un prix, on crée une nouvelle version (copie en brouillon) ;
      son activation clôt la version précédente la veille de sa date de début.

    Deux BPU actifs d'un même client, opérateur et contrat ne peuvent pas se chevaucher.
    """
    _name = 'telecom.price.list'
    _inherit = ['telecom.workflow.mixin']
    _description = 'BPU (bordereau de prix unitaires)'
    _order = 'partner_id, contract_ref, version desc'

    _telecom_audit_fields = ('name', 'partner_id', 'operator_id', 'contract_ref', 'date_start', 'date_end')
    _telecom_state_transitions = {
        'draft': ('active',),
        'active': ('closed',),
    }
    _telecom_locked_states = ('active', 'closed')
    _telecom_locked_writable_fields = ('date_end', 'note')
    _telecom_deletable_states = ('draft',)

    name = fields.Char(string='Nom', required=True)
    partner_id = fields.Many2one('res.partner', string='Client', required=True, index=True,
                                 ondelete='restrict', domain="[('is_company', '=', True)]")
    operator_id = fields.Many2one('res.partner', string='Opérateur', index=True, ondelete='restrict',
                                  domain="[('telecom_is_operator', '=', True)]")
    contract_ref = fields.Char(string='Référence du contrat')
    version = fields.Integer(string='Version', default=1, readonly=True, copy=False)
    previous_id = fields.Many2one('telecom.price.list', string='Version précédente', readonly=True,
                                  copy=False, index=True, ondelete='restrict')
    date_start = fields.Date(string='Début de validité', required=True, default=fields.Date.context_today)
    date_end = fields.Date(string='Fin de validité')
    state = fields.Selection(PRICE_LIST_STATES, string='État', default='draft', required=True,
                             readonly=True, copy=False, index=True)
    company_id = fields.Many2one('res.company', string='Société', required=True,
                                 default=lambda self: self.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id', string='Devise')
    line_ids = fields.One2many('telecom.price.line', 'price_list_id', string='Prix', copy=True)
    line_count = fields.Integer(string='Nombre de prix', compute='_compute_line_count')
    note = fields.Text(string='Notes')

    @api.depends('name', 'version')
    def _compute_display_name(self):
        for price_list in self:
            price_list.display_name = f'{price_list.name} (v{price_list.version})'

    @api.depends('line_ids')
    def _compute_line_count(self):
        for price_list in self:
            price_list.line_count = len(price_list.line_ids)

    @api.constrains('date_start', 'date_end')
    def _check_dates(self):
        for price_list in self:
            if price_list.date_end and price_list.date_end < price_list.date_start:
                raise ValidationError(self.env._(
                    '%(bpu)s : la fin de validité précède le début.', bpu=price_list.display_name))

    @api.constrains('state', 'date_start', 'date_end', 'partner_id', 'operator_id', 'contract_ref')
    def _check_no_overlap(self):
        for price_list in self.filtered(lambda p: p.state == 'active'):
            domain = [
                ('id', '!=', price_list.id),
                ('state', '=', 'active'),
                ('partner_id', '=', price_list.partner_id.id),
                ('operator_id', '=', price_list.operator_id.id),
                ('contract_ref', '=', price_list.contract_ref or False),
                '|', ('date_end', '=', False), ('date_end', '>=', price_list.date_start),
            ]
            if price_list.date_end:
                domain.append(('date_start', '<=', price_list.date_end))
            other = self.sudo().search(domain, limit=1)
            if other:
                raise ValidationError(self.env._(
                    '%(bpu)s chevauche le BPU actif %(other)s (même client, opérateur et contrat).',
                    bpu=price_list.display_name, other=other.display_name))

    # --- Workflow -----------------------------------------------------------------------------

    def action_activate(self):
        for price_list in self:
            if not price_list.line_ids:
                raise UserError(self.env._('%(bpu)s : aucun prix, activation impossible.',
                                           bpu=price_list.display_name))
            previous = price_list.previous_id
            if previous.state == 'active':
                end = price_list.date_start - timedelta(days=1)
                if end < previous.date_start:
                    raise UserError(self.env._(
                        '%(bpu)s doit commencer après le début de la version précédente.',
                        bpu=price_list.display_name))
                if not previous.date_end or previous.date_end > end:
                    previous.date_end = end
                previous.telecom_set_state('closed', comment=self.env._(
                    'Remplacé par la version %(version)s.', version=price_list.version))
            price_list.telecom_set_state('active')
        return True

    def action_close(self):
        today = fields.Date.context_today(self)
        for price_list in self:
            if not price_list.date_end or price_list.date_end > today:
                price_list.date_end = max(today, price_list.date_start)
        self.telecom_set_state('closed')
        return True

    def action_new_version(self):
        self.ensure_one()
        if self.state == 'draft':
            raise UserError(self.env._('Ce BPU est en brouillon : modifier directement ses prix.'))
        if self.search_count([('previous_id', '=', self.id)]):
            raise UserError(self.env._('Une version suivante de ce BPU existe déjà.'))
        new = self.copy({
            'name': self.name,  # même nom : la version les distingue (Odoo ajouterait « (copy) »)
            'version': self.version + 1,
            'previous_id': self.id,
            'date_start': max(fields.Date.context_today(self), self.date_start + timedelta(days=1)),
            'date_end': False,
        })
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': new.id,
            'view_mode': 'form',
        }

    # --- Recherche des prix -------------------------------------------------------------------

    @api.model
    def _find_active(self, partner, date, operator=None):
        """BPU actif du client (société mère du contact) à la date donnée ; vide s'il y en a plusieurs."""
        if not partner:
            return self.browse()
        domain = [
            ('state', '=', 'active'),
            ('partner_id', '=', partner.commercial_partner_id.id),
            ('date_start', '<=', date),
            '|', ('date_end', '=', False), ('date_end', '>=', date),
        ]
        if operator:
            domain.append(('operator_id', '=', operator.id))
        price_lists = self.search(domain, limit=2)
        return price_lists if len(price_lists) == 1 else self.browse()

    def _get_price_line(self, product):
        self.ensure_one()
        return self.line_ids.filtered(lambda line: line.service_id.product_id == product)[:1]
