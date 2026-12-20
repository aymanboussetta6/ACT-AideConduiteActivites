from odoo import api, fields, models
from odoo.exceptions import UserError


class TelecomPriceLine(models.Model):
    """Prix unitaire d'une prestation dans un BPU. Modifiable seulement tant que le BPU est en brouillon."""
    _name = 'telecom.price.line'
    _inherit = ['telecom.audit.mixin']
    _description = 'Ligne de BPU'
    _order = 'price_list_id, sequence, id'

    _telecom_audit_fields = ('service_id', 'external_code', 'name', 'price_unit')

    price_list_id = fields.Many2one('telecom.price.list', string='BPU', required=True, index=True,
                                    ondelete='cascade')
    sequence = fields.Integer(default=10)
    service_id = fields.Many2one('telecom.service', string='Prestation', required=True, index=True,
                                 ondelete='restrict')
    product_id = fields.Many2one(related='service_id.product_id', string='Article')
    external_code = fields.Char(string='Code BPU', help='Code de la prestation dans le BPU du client.')
    name = fields.Char(string='Libellé', compute='_compute_name', store=True, readonly=False,
                       precompute=True, required=True)
    uom_id = fields.Many2one(related='service_id.uom_id', string='Unité')
    price_unit = fields.Float(string='Prix unitaire HT', digits='Product Price', required=True)
    currency_id = fields.Many2one(related='price_list_id.currency_id')
    state = fields.Selection(related='price_list_id.state', string='État du BPU')
    partner_id = fields.Many2one(related='price_list_id.partner_id', string='Client')

    _service_unique = models.Constraint(
        'UNIQUE(price_list_id, service_id)', 'Cette prestation figure déjà dans ce BPU.')

    @api.depends('service_id')
    def _compute_name(self):
        for line in self:
            if not line.name and line.service_id:
                line.name = line.service_id.name

    def _check_editable(self, price_lists):
        frozen = price_lists.filtered(lambda p: p.state != 'draft')
        if frozen:
            raise UserError(self.env._(
                '%(bpu)s n’est plus en brouillon : ses prix sont figés. Créer une nouvelle version.',
                bpu=frozen[0].display_name))

    @api.model_create_multi
    def create(self, vals_list):
        price_lists = self.env['telecom.price.list'].browse(
            [vals['price_list_id'] for vals in vals_list if vals.get('price_list_id')])
        self._check_editable(price_lists)
        return super().create(vals_list)

    def write(self, vals):
        self._check_editable(self.price_list_id)
        if vals.get('price_list_id'):
            self._check_editable(self.env['telecom.price.list'].browse(vals['price_list_id']))
        return super().write(vals)

    def unlink(self):
        self._check_editable(self.price_list_id)
        return super().unlink()
