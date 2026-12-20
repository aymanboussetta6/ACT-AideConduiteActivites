from odoo import api, fields, models
from odoo.exceptions import ValidationError


class SaleOrder(models.Model):
    """Commande client : rattachée à une affaire du même client (contrôlé à la confirmation)."""
    _inherit = 'sale.order'

    telecom_agency_id = fields.Many2one('telecom.agency', string='Agence', compute='_compute_telecom_agency_id',
                                        store=True, index=True)

    @api.depends('project_id.telecom_affair_type', 'project_id.agency_id')
    def _compute_telecom_agency_id(self):
        for order in self:
            project = order.project_id
            order.telecom_agency_id = project.agency_id if project.telecom_affair_type else False

    @api.depends('project_id')
    def _compute_telecom_price_list_id(self):
        return super()._compute_telecom_price_list_id()

    def _telecom_default_price_list(self):
        """Le BPU de l'affaire prime sur le BPU trouvé d'après le client."""
        price_list = self.project_id.sudo().telecom_price_list_id
        if price_list and price_list.state == 'active':
            return self.env['telecom.price.list'].browse(price_list.id)
        return super()._telecom_default_price_list()

    def _telecom_affair_error(self, confirming=True):
        """Message d'erreur si la commande ne respecte pas les règles d'affaire, sinon False.

        À la confirmation, l'affaire ne doit pas non plus être clôturée ou annulée."""
        self.ensure_one()
        affair = self.project_id
        if not affair:
            return self.env._('%(order)s : une commande client doit être rattachée à une affaire.',
                              order=self.name)
        if not affair.telecom_affair_type:
            return self.env._('%(order)s : le projet %(project)s n’est pas une affaire.',
                              order=self.name, project=affair.display_name)
        if confirming and affair.telecom_state in ('closed', 'cancelled'):
            return self.env._('%(order)s : l’affaire %(affair)s est clôturée ou annulée.',
                              order=self.name, affair=affair.display_name)
        if (affair.telecom_affair_type == 'client'
                and affair.partner_id.commercial_partner_id != self.partner_id.commercial_partner_id):
            return self.env._('%(order)s : le client de la commande et celui de l’affaire %(affair)s diffèrent.',
                              order=self.name, affair=affair.display_name)
        return False

    def _confirmation_error_message(self):
        return super()._confirmation_error_message() or self._telecom_affair_error()

    @api.constrains('state', 'project_id', 'partner_id')
    def _check_telecom_confirmed_affair(self):
        for order in self.filtered(lambda o: o.state == 'sale'):
            error = order._telecom_affair_error(confirming=False)
            if error:
                raise ValidationError(error)

    @api.constrains('client_order_ref', 'partner_id', 'state')
    def _check_telecom_client_order_ref(self):
        for order in self.filtered(lambda o: o.client_order_ref and o.state != 'cancel'):
            duplicate = self.sudo().search([
                ('id', '!=', order.id),
                ('state', '!=', 'cancel'),
                ('partner_id', 'child_of', order.partner_id.commercial_partner_id.id),
                ('client_order_ref', '=', order.client_order_ref),
            ], limit=1)
            if duplicate:
                raise ValidationError(self.env._(
                    'La commande client %(ref)s est déjà enregistrée (%(order)s).',
                    ref=order.client_order_ref, order=duplicate.name))
