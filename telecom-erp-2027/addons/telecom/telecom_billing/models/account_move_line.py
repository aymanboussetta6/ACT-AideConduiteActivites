from odoo import fields, models
from odoo.addons.telecom_core.models.telecom_workflow_mixin import CTX_TRANSITION
from odoo.exceptions import UserError

# Une ligne de facture issue de la production garde la quantité et le prix de la production.
PRODUCTION_LOCKED_FIELDS = {'product_id', 'quantity', 'price_unit', 'discount', 'product_uom_id'}


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    telecom_production_line_ids = fields.One2many(
        'telecom.production.line', 'invoice_line_id', string='Production facturée', readonly=True,
        groups='telecom_core.group_telecom_project_manager,telecom_core.group_telecom_finance')

    def write(self, vals):
        if PRODUCTION_LOCKED_FIELDS & set(vals) and not self.env.context.get(CTX_TRANSITION):
            linked = self.sudo().filtered('telecom_production_line_ids')
            if linked:
                raise UserError(self.env._(
                    'La ligne « %(line)s » vient de la production : sa prestation, sa quantité et son prix sont ceux '
                    'de la production validée et acceptée.', line=linked[0].name))
        return super().write(vals)

    def unlink(self):
        production_lines = self.sudo().telecom_production_line_ids
        if production_lines:
            production_lines.with_context(**{CTX_TRANSITION: True}).write({'invoice_line_id': False})
        return super().unlink()
