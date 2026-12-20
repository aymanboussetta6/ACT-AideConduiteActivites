from odoo import fields, models


class TelecomProduction(models.Model):
    _inherit = 'telecom.production'

    document_ids = fields.One2many('telecom.document', 'production_id', string='Justificatifs',
                                   domain=[('state', '=', 'current')])
    document_count = fields.Integer(string='Nombre de justificatifs', compute='_compute_document_count')

    def _compute_document_count(self):
        for production in self:
            production.document_count = len(production.document_ids)

    def _telecom_missing_document_types(self):
        """Types de justificatifs requis pour valider la déclaration et pas encore déposés."""
        self.ensure_one()
        required = self.env['telecom.document.type'].sudo().search([('required_for_validation', '=', True)])
        required = required.filtered(lambda doc_type: doc_type._telecom_applies_to(self))
        return required - self.sudo().document_ids.type_id

    def _telecom_validation_errors(self):
        errors = super()._telecom_validation_errors()
        missing = self._telecom_missing_document_types()
        if missing:
            errors.append(self.env._('justificatifs manquants : %(types)s', types=', '.join(missing.mapped('name'))))
        return errors
