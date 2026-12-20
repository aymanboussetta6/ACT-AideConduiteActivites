from odoo import api, fields, models
from odoo.exceptions import UserError

from .parsers import FORMATS

SYSTEMS = [
    ('fmapp', 'FMAPP'),
    ('cos', 'COS'),
    ('act', 'ACT'),
    ('accounting', 'Logiciel comptable'),
    ('reprise', 'Reprise de données'),
    ('other', 'Autre système'),
]

CONNECTOR_STATES = [
    ('waiting', 'En attente de fichiers réels'),
    ('draft', 'Correspondance en cours'),
    ('validated', 'Validé'),
]

# Modèles qu'un connecteur générique peut alimenter. Les flux métier (acceptations de production, factures,
# écritures comptables…) auront chacun leur traitement dédié, écrit à partir des fichiers réels.
# Modèles cibles autorisés : référentiels et données de reprise, jamais de pièce financière (factures, écritures).
# Chaque import reste soumis aux droits de l'utilisateur et aux règles du modèle (simulation à la prévisualisation).
ALLOWED_TARGET_MODELS = (
    'res.partner',              # clients, fournisseurs, sous-traitants, opérateurs
    'telecom.project.site',     # sites d'une affaire
    'telecom.service',          # prestations
    'telecom.price.line',       # prix d'un BPU en brouillon (reprise des BPU)
    'hr.employee',              # collaborateurs (reprise)
    'telecom.employee.cost',    # coûts horaires chargés (reprise, contrôle de gestion)
)


class TelecomConnector(models.Model):
    """Configuration d'un échange avec un système externe : format, colonnes, clé de doublon, modèle cible."""
    _name = 'telecom.connector'
    _inherit = ['telecom.audit.mixin']
    _description = 'Connecteur d’échange'
    _order = 'sequence, name'

    _telecom_audit_fields = ('state', 'target_model_id', 'file_format', 'key_columns', 'on_duplicate',
                             'csv_delimiter', 'encoding', 'header_row', 'record_path')

    name = fields.Char(string='Nom', required=True)
    code = fields.Char(string='Code', required=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    system = fields.Selection(SYSTEMS, string='Système', required=True, default='other')
    state = fields.Selection(CONNECTOR_STATES, string='État', required=True, default='waiting', readonly=True,
                             copy=False)
    target_model_id = fields.Many2one(
        'ir.model', string='Données importées', ondelete='cascade',
        domain=[('model', 'in', ALLOWED_TARGET_MODELS)])
    target_model = fields.Char(related='target_model_id.model', string='Modèle cible')
    file_format = fields.Selection([('auto', 'Détection automatique')] + FORMATS, string='Format attendu',
                                   required=True, default='auto')
    encoding = fields.Char(string='Encodage', help='Vide : UTF-8, puis Windows-1252.')
    csv_delimiter = fields.Char(string='Séparateur CSV', size=1, help='Vide : détecté automatiquement.')
    header_row = fields.Integer(string='Ligne d’en-tête', default=1)
    record_path = fields.Char(string='Élément des enregistrements',
                              help='XML : balise de chaque enregistrement ; JSON : chemin de la liste (a.b).')
    key_columns = fields.Char(string='Colonnes clés',
                              help='Colonnes du fichier, séparées par des virgules, qui identifient un '
                                   'enregistrement : base de la détection des doublons.')
    on_duplicate = fields.Selection([('skip', 'Ignorer la ligne'), ('update', 'Mettre à jour l’enregistrement')],
                                    string='Enregistrement déjà importé', required=True, default='skip')
    mapping_ids = fields.One2many('telecom.external.mapping', 'connector_id', string='Correspondance des colonnes',
                                  copy=True)
    sample_attachment_ids = fields.Many2many('ir.attachment', string='Fichiers d’exemple réels (anonymisés)')
    note = fields.Text(string='Notes')
    batch_count = fields.Integer(string='Imports', compute='_compute_batch_count')

    _code_unique = models.Constraint('UNIQUE(code)', 'Ce code de connecteur existe déjà.')

    def _compute_batch_count(self):
        counts = dict(self.env['telecom.import.batch']._read_group(
            [('connector_id', 'in', self.ids)], ['connector_id'], ['__count']))
        for connector in self:
            connector.batch_count = counts.get(connector, 0)

    @api.constrains('header_row')
    def _check_header_row(self):
        for connector in self:
            if connector.header_row < 1:
                raise UserError(self.env._('La ligne d’en-tête commence à 1.'))

    def key_column_list(self):
        self.ensure_one()
        return [column.strip() for column in (self.key_columns or '').split(',') if column.strip()]

    def action_start_mapping(self):
        """Fichiers réels reçus : la correspondance peut être établie et testée (prévisualisation)."""
        for connector in self:
            if not connector.sample_attachment_ids:
                raise UserError(self.env._(
                    '%(connector)s : joindre d’abord des fichiers d’exemple réels (anonymisés). Aucun format '
                    'n’est supposé.', connector=connector.name))
        self.write({'state': 'draft'})
        return True

    def action_validate(self):
        for connector in self:
            if not connector.sample_attachment_ids:
                raise UserError(self.env._('%(connector)s : aucun fichier d’exemple réel.', connector=connector.name))
            if not connector.target_model_id or not connector.mapping_ids:
                raise UserError(self.env._(
                    '%(connector)s : modèle cible et correspondance des colonnes requis.', connector=connector.name))
            if not connector.key_column_list():
                raise UserError(self.env._(
                    '%(connector)s : indiquer les colonnes clés (détection des doublons).', connector=connector.name))
        self.write({'state': 'validated'})
        return True

    def action_back_to_draft(self):
        self.write({'state': 'draft'})
        return True

    def action_open_batches(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Imports'),
            'res_model': 'telecom.import.batch',
            'view_mode': 'list,form',
            'domain': [('connector_id', '=', self.id)],
            'context': {'default_connector_id': self.id},
        }
