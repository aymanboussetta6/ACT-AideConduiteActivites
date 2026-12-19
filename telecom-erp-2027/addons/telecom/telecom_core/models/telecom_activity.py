from odoo import fields, models

ACTIVITY_CATEGORIES = [
    ('production', 'Production terrain'),
    ('study', 'Études / bureau'),
    ('travel', 'Déplacement'),
    ('waiting', 'Attente / aléa'),
    ('training', 'Formation'),
    ('admin', 'Administratif'),
    ('other', 'Autre'),
]


class TelecomActivity(models.Model):
    """Types d'activités : utilisés par le pointage et la production pour qualifier le temps passé."""
    _name = 'telecom.activity'
    _inherit = ['telecom.audit.mixin']
    _description = "Type d'activité"
    _order = 'sequence, name'

    _telecom_audit_fields = ('name', 'code', 'category', 'is_productive', 'is_billable', 'active')

    name = fields.Char(string='Libellé', required=True, translate=True)
    code = fields.Char(string='Code', required=True, help='Code court, unique, utilisé dans les imports.')
    category = fields.Selection(ACTIVITY_CATEGORIES, string='Catégorie', required=True, default='production')
    is_productive = fields.Boolean(string='Temps productif', default=True,
                                   help='Compté dans le temps productif (indicateurs de productivité).')
    is_billable = fields.Boolean(string='Facturable', default=True,
                                 help='Le temps passé peut donner lieu à facturation.')
    sequence = fields.Integer(string='Ordre', default=10)
    active = fields.Boolean(string='Actif', default=True)
    description = fields.Text(string='Description')

    _code_unique = models.Constraint('UNIQUE(code)', "Ce code d'activité existe déjà.")
