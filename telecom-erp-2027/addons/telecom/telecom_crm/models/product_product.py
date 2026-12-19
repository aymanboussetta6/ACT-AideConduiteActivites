from odoo import fields, models


class ProductProduct(models.Model):
    _inherit = 'product.product'

    telecom_service_ids = fields.One2many('telecom.service', 'product_id', string='Prestation')
