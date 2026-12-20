from odoo import api, fields, models
from odoo.exceptions import ValidationError

DOCUMENT_SCOPES = [
    ('affair', 'Affaire'),
    ('site', 'Site'),
    ('production', 'Déclaration de production'),
]


class TelecomDocumentType(models.Model):
    """Type de document (photos, compte rendu, DOE, PV…) et règles associées."""
    _name = 'telecom.document.type'
    _inherit = ['telecom.audit.mixin']
    _description = 'Type de document'
    _order = 'sequence, name'

    _telecom_audit_fields = ('code', 'name', 'scope', 'required_for_validation', 'activity_ids', 'active')

    sequence = fields.Integer(default=10)
    code = fields.Char(string='Code', required=True)
    name = fields.Char(string='Libellé', required=True, translate=True)
    scope = fields.Selection(DOCUMENT_SCOPES, string='Rattachement', required=True, default='affair',
                             help="Niveau auquel le document doit être rattaché, en plus de l'affaire.")
    required_for_validation = fields.Boolean(
        string='Requis pour valider une déclaration',
        help="Une déclaration de production ne peut être validée en interne sans au moins un document "
             "en vigueur de ce type.")
    activity_ids = fields.Many2many(
        'telecom.activity', string="Limité aux types d'activité",
        help="Vide : requis pour toutes les déclarations. Sinon : requis seulement si une prestation déclarée "
             "relève d'un de ces types d'activité.")
    description = fields.Text(string='Consignes', translate=True,
                              help='Ce que doit contenir le document (affiché au dépôt).')
    active = fields.Boolean(default=True)

    _code_unique = models.Constraint('UNIQUE(code)', 'Ce code de type de document existe déjà.')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('code'):
                vals['code'] = vals['code'].strip().upper()
        return super().create(vals_list)

    def write(self, vals):
        if vals.get('code'):
            vals['code'] = vals['code'].strip().upper()
        return super().write(vals)

    @api.constrains('scope', 'required_for_validation')
    def _check_required_scope(self):
        for doc_type in self:
            if doc_type.required_for_validation and doc_type.scope != 'production':
                raise ValidationError(self.env._(
                    '%(type)s : seul un type rattaché à la déclaration de production peut être requis pour la '
                    'valider.', type=doc_type.name))

    def _telecom_applies_to(self, production):
        """Le type est-il exigé pour cette déclaration ?"""
        self.ensure_one()
        if not self.activity_ids:
            return True
        return bool(self.activity_ids & production.sudo().line_ids.service_id.activity_id)
