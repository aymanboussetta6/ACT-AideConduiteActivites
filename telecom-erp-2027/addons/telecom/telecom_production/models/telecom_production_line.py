from odoo import api, fields, models
from odoo.addons.telecom_core.models.telecom_workflow_mixin import CTX_TRANSITION
from odoo.exceptions import UserError, ValidationError

from .telecom_production import FINANCE_GROUPS

# Champs modifiables selon l'état de la déclaration.
EDITABLE_BY_STATE = {
    'draft': None,          # tout, sauf la quantité validée
    'to_correct': None,
    'in_review': {'qty_validated', 'comment'},
}


class TelecomProductionLine(models.Model):
    """Prestation réalisée : quantité déclarée, quantité validée par le contrôle, prix figé depuis le BPU."""
    _name = 'telecom.production.line'
    _inherit = ['telecom.audit.mixin']
    _description = 'Ligne de production'
    _order = 'production_id, sequence, id'

    _telecom_audit_fields = ('service_id', 'qty_declared', 'qty_validated', 'price_unit')

    production_id = fields.Many2one('telecom.production', string='Déclaration', required=True, index=True,
                                    ondelete='cascade')
    state = fields.Selection(related='production_id.state', string='État')
    agency_id = fields.Many2one(related='production_id.agency_id', store=True, index=True, string='Agence')
    sequence = fields.Integer(default=10)
    service_id = fields.Many2one('telecom.service', string='Prestation', required=True, index=True,
                                 ondelete='restrict')
    uom_id = fields.Many2one(related='service_id.uom_id', string='Unité')
    comment = fields.Char(string='Commentaire')
    qty_declared = fields.Float(string='Quantité déclarée', digits='Product Unit', required=True, default=1.0)
    qty_validated = fields.Float(string='Quantité validée', digits='Product Unit', default=0.0,
                                 help='Quantité retenue au contrôle interne (au plus la quantité déclarée).')
    price_line_id = fields.Many2one('telecom.price.line', string='Ligne de BPU', readonly=True,
                                    compute='_compute_price', store=True, precompute=True, groups=FINANCE_GROUPS)
    price_source = fields.Selection([('bpu', 'BPU'), ('manual', 'Saisi manuellement')], string='Origine du prix',
                                     compute='_compute_price', store=True, precompute=True, groups=FINANCE_GROUPS)
    price_unit = fields.Float(string='Prix unitaire HT', digits='Product Price', compute='_compute_price',
                              store=True, readonly=False, precompute=True, groups=FINANCE_GROUPS,
                              help='Repris du BPU de l’affaire à la saisie, puis figé.')
    currency_id = fields.Many2one(related='production_id.currency_id')
    amount_declared = fields.Monetary(string='Montant déclaré HT', compute='_compute_amounts', store=True,
                                      groups=FINANCE_GROUPS)
    amount_validated = fields.Monetary(string='Montant validé HT', compute='_compute_amounts', store=True,
                                       groups=FINANCE_GROUPS)
    order_line_id = fields.Many2one('sale.order.line', string='Ligne de commande', index='btree_not_null',
                                    ondelete='restrict', groups=FINANCE_GROUPS,
                                    domain="[('order_id', '=', parent.order_id)]")
    invoice_line_id = fields.Many2one('account.move.line', string='Ligne de facture', readonly=True, copy=False,
                                      index='btree_not_null', ondelete='restrict', groups=FINANCE_GROUPS,
                                      help='Renseignée par la facturation (phase 6) : une ligne de production '
                                           'n’est facturée qu’une fois.')

    _invoice_line_unique = models.Constraint(
        'UNIQUE(invoice_line_id)', 'Cette ligne de facture est déjà liée à une autre ligne de production.')

    @api.depends('service_id', 'production_id.project_id')
    def _compute_price(self):
        for line in self:
            price_list = line.production_id.project_id.sudo().telecom_price_list_id
            price_line = price_list.line_ids.filtered(lambda p, line=line: p.service_id == line.service_id)[:1] \
                if price_list and line.service_id else self.env['telecom.price.line']
            if price_line:
                line.price_line_id = price_line
                line.price_unit = price_line.price_unit
                line.price_source = 'bpu'
            else:
                line.price_line_id = False
                line.price_source = 'manual'
                if not line.price_unit:
                    line.price_unit = 0.0

    @api.depends('qty_declared', 'qty_validated', 'price_unit')
    def _compute_amounts(self):
        for line in self:
            line.amount_declared = line.qty_declared * line.price_unit
            line.amount_validated = line.qty_validated * line.price_unit

    @api.constrains('qty_declared', 'qty_validated')
    def _check_quantities(self):
        for line in self:
            if line.qty_declared < 0 or line.qty_validated < 0:
                raise ValidationError(self.env._('Les quantités ne peuvent pas être négatives.'))
            if line.qty_validated > line.qty_declared:
                raise ValidationError(self.env._(
                    '%(service)s : la quantité validée (%(validated)s) dépasse la quantité déclarée (%(declared)s).',
                    service=line.service_id.display_name, validated=line.qty_validated, declared=line.qty_declared))

    @api.constrains('order_line_id', 'service_id')
    def _check_order_line(self):
        for line in self.sudo():
            order_line = line.order_line_id
            if not order_line:
                continue
            if order_line.order_id != line.production_id.order_id:
                raise ValidationError(
                    self.env._('La ligne de commande doit appartenir à la commande de la déclaration.'))
            if order_line.product_id != line.service_id.product_id:
                raise ValidationError(self.env._('La ligne de commande porte sur une autre prestation.'))

    def _check_editable(self, productions, fnames=None):
        """Brouillon / à corriger : saisie libre, sauf la quantité validée ; en contrôle : quantité validée et
        commentaire seulement ; ensuite : plus rien. fnames vide = création ou suppression de lignes."""
        for production in productions:
            state = production.state
            if state not in EDITABLE_BY_STATE:
                raise UserError(self.env._(
                    '%(prod)s est à l’état « %(state)s » : ses prestations ne sont plus modifiables.',
                    prod=production.display_name, state=production._telecom_state_label(state)))
            allowed = EDITABLE_BY_STATE[state]
            if allowed is None:
                if fnames and 'qty_validated' in fnames:
                    raise UserError(self.env._('La quantité validée se saisit au contrôle de la déclaration.'))
            elif not fnames or set(fnames) - allowed:
                raise UserError(self.env._(
                    '%(prod)s est en contrôle : seules les quantités validées sont modifiables.',
                    prod=production.display_name))

    @api.model_create_multi
    def create(self, vals_list):
        productions = self.env['telecom.production'].browse(
            [vals['production_id'] for vals in vals_list if vals.get('production_id')])
        self._check_editable(productions)
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.context.get(CTX_TRANSITION):
            self._check_editable(self.production_id, fnames=set(vals))
        if 'production_id' in vals:
            raise UserError(self.env._("Une ligne de production ne change pas de déclaration."))
        return super().write(vals)

    def unlink(self):
        self._check_editable(self.production_id)
        return super().unlink()
