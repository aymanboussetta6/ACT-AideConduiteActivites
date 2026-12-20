from odoo import api, fields, models


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    telecom_price_list_id = fields.Many2one(
        'telecom.price.list', string='BPU', index='btree_not_null',
        compute='_compute_telecom_price_list_id', store=True, readonly=False, precompute=True,
        domain="[('state', '=', 'active')]",
        help='Bordereau de prix unitaires appliqué : les prix des prestations qui y figurent en sont repris.',
    )

    def _telecom_default_price_list(self):
        """BPU proposé : le BPU actif unique du client à la date de la commande."""
        self.ensure_one()
        date = fields.Date.to_date(self.date_order) or fields.Date.context_today(self)
        return self.env['telecom.price.list']._find_active(self.partner_id, date)

    @api.depends('partner_id', 'date_order')
    def _compute_telecom_price_list_id(self):
        for order in self:
            if order.state not in ('draft', 'sent'):
                continue
            default = order._telecom_default_price_list()
            current = order.telecom_price_list_id
            if default:
                order.telecom_price_list_id = default
            elif current and current.partner_id != order.partner_id.commercial_partner_id:
                order.telecom_price_list_id = False

    @api.onchange('telecom_price_list_id')
    def _onchange_telecom_price_list_id(self):
        if self.order_line and not self.env.context.get('sale_onchange_first_call'):
            self._recompute_prices()

    def write(self, vals):
        result = super().write(vals)
        if 'telecom_price_list_id' in vals:
            self.filtered(lambda o: o.state in ('draft', 'sent'))._recompute_prices()
        return result


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    telecom_price_line_id = fields.Many2one(
        'telecom.price.line', string='Ligne de BPU', compute='_compute_telecom_price_line_id',
        compute_sudo=True, help='Prix du BPU de la commande pour cet article, le cas échéant.')

    @api.depends('product_id', 'order_id.telecom_price_list_id')
    def _compute_telecom_price_line_id(self):
        for line in self:
            price_list = line.order_id.telecom_price_list_id
            line.telecom_price_line_id = price_list._get_price_line(line.product_id) if price_list else False

    def _get_display_price(self):
        self.ensure_one()
        price_list = self.order_id.telecom_price_list_id
        if price_list and self.product_id and not self.combo_item_id:
            price_line = price_list.sudo()._get_price_line(self.product_id)
            if price_line:
                price = price_line.price_unit
                # Le BPU est exprimé dans l'unité de la prestation et la devise de la société.
                if self.product_uom_id and price_line.uom_id and self.product_uom_id != price_line.uom_id:
                    price = price_line.uom_id._compute_price(price, self.product_uom_id)
                if price_line.currency_id and self.currency_id and price_line.currency_id != self.currency_id:
                    price = price_line.currency_id._convert(
                        price, self.currency_id, self.company_id,
                        fields.Date.to_date(self.order_id.date_order) or fields.Date.today())
                return price
        return super()._get_display_price()
