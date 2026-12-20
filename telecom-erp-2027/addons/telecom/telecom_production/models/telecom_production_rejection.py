from odoo import fields, models
from odoo.exceptions import UserError

REJECTION_ORIGINS = [
    ('internal', 'Contrôle interne'),
    ('client', 'Client / donneur d’ordre'),
]


class TelecomProductionRejectionReason(models.Model):
    _name = 'telecom.production.rejection.reason'
    _inherit = ['telecom.audit.mixin']
    _description = 'Motif de rejet de production'
    _order = 'sequence, name'

    _telecom_audit_fields = ('name', 'code', 'active')

    name = fields.Char(string='Motif', required=True, translate=True)
    code = fields.Char(string='Code', required=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)

    _code_unique = models.Constraint('UNIQUE(code)', 'Ce code de motif existe déjà.')


class TelecomProductionRejection(models.Model):
    """Rejet d'une déclaration (contrôle interne ou client) : conservé définitivement."""
    _name = 'telecom.production.rejection'
    _description = 'Rejet de production'
    _order = 'date desc, id desc'

    production_id = fields.Many2one('telecom.production', string='Déclaration', required=True, index=True,
                                    ondelete='cascade')
    agency_id = fields.Many2one(related='production_id.agency_id', store=True, index=True, string='Agence')
    project_id = fields.Many2one(related='production_id.project_id', store=True, string='Affaire')
    date = fields.Datetime(string='Date', required=True, default=fields.Datetime.now, readonly=True)
    user_id = fields.Many2one('res.users', string='Par', required=True, default=lambda self: self.env.user,
                              readonly=True)
    origin = fields.Selection(REJECTION_ORIGINS, string='Origine', required=True, readonly=True)
    reason_id = fields.Many2one('telecom.production.rejection.reason', string='Motif', required=True,
                                readonly=True, ondelete='restrict')
    comment = fields.Text(string='Commentaire', required=True, readonly=True)

    def write(self, vals):
        raise UserError(self.env._('Un rejet enregistré ne peut pas être modifié.'))

    def unlink(self):
        raise UserError(self.env._('Un rejet enregistré ne peut pas être supprimé.'))
