from odoo import api, fields, models

# Champs de la prestation recopiés sur l'article de vente associé.
PRODUCT_SYNC = {'name': 'name', 'code': 'default_code', 'uom_id': 'uom_id', 'active': 'active'}


class TelecomService(models.Model):
    """Prestation du catalogue interne (ex. « Raccordement client FTTH », « Pose de câble en conduite »).

    Chaque prestation a son article de vente de type service, créé et tenu à jour automatiquement :
    devis, commandes et factures restent des documents Odoo standard. Les prix sont dans les BPU.
    """
    _name = 'telecom.service'
    _inherit = ['telecom.audit.mixin']
    _description = 'Prestation'
    _order = 'code'

    _telecom_audit_fields = ('code', 'name', 'uom_id', 'activity_id', 'active')

    code = fields.Char(string='Code', required=True, help='Code interne unique, ex. RACC-FTTH.')
    name = fields.Char(string='Libellé', required=True)
    uom_id = fields.Many2one('uom.uom', string='Unité', required=True,
                             default=lambda self: self.env.ref('uom.product_uom_unit'))
    activity_id = fields.Many2one('telecom.activity', string="Type d'activité",
                                  help='Nature du travail (production, étude, déplacement…).')
    product_id = fields.Many2one('product.product', string='Article de vente', readonly=True, copy=False,
                                 ondelete='restrict', index=True)
    description = fields.Text(string='Description')
    active = fields.Boolean(string='Active', default=True)
    price_line_count = fields.Integer(string='Lignes de BPU', compute='_compute_price_line_count')

    _code_unique = models.Constraint('UNIQUE(code)', 'Ce code de prestation existe déjà.')
    _product_unique = models.Constraint('UNIQUE(product_id)', 'Cet article est déjà lié à une prestation.')

    @api.depends('code', 'name')
    def _compute_display_name(self):
        for service in self:
            service.display_name = f'[{service.code}] {service.name}' if service.code else service.name

    def _compute_price_line_count(self):
        counts = dict(self.env['telecom.price.line']._read_group(
            [('service_id', 'in', self.ids)], ['service_id'], ['__count']))
        for service in self:
            service.price_line_count = counts.get(service, 0)

    @staticmethod
    def _normalize(vals):
        if vals.get('code'):
            vals['code'] = vals['code'].strip().upper()
        return vals

    def _prepare_product_values(self):
        self.ensure_one()
        return {
            'name': self.name,
            'default_code': self.code,
            'type': 'service',
            'uom_id': self.uom_id.id,
            'sale_ok': True,
            'purchase_ok': False,
            'invoice_policy': 'delivery',
            'list_price': 0.0,
            'active': self.active,
        }

    @api.model_create_multi
    def create(self, vals_list):
        services = super().create([self._normalize(vals) for vals in vals_list])
        for service in services:
            # Les responsables du référentiel n'ont pas forcément les droits sur les articles.
            service.product_id = self.env['product.product'].sudo().create(service._prepare_product_values())
        return services

    def write(self, vals):
        result = super().write(self._normalize(vals))
        product_vals_keys = set(PRODUCT_SYNC) & set(vals)
        if product_vals_keys:
            for service in self.filtered('product_id'):
                values = {}
                for fname in product_vals_keys:
                    value = service[fname]
                    values[PRODUCT_SYNC[fname]] = value.id if isinstance(value, models.BaseModel) else value
                service.product_id.sudo().with_context(active_test=False).product_tmpl_id.write(values)
        return result

    def action_open_price_lines(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Lignes de BPU'),
            'res_model': 'telecom.price.line',
            'view_mode': 'list',
            'domain': [('service_id', '=', self.id)],
        }
