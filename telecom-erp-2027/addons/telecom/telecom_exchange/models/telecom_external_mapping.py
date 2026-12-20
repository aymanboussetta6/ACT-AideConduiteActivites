from ast import literal_eval
from datetime import datetime

from odoo import api, fields, models
from odoo.exceptions import ValidationError

TRANSFORMS = [
    ('none', 'Aucune'),
    ('strip', 'Espaces retirés'),
    ('upper', 'Majuscules'),
    ('lower', 'Minuscules'),
]
TRUE_VALUES = {'1', 'oui', 'o', 'yes', 'y', 'true', 'vrai', 'x'}
FALSE_VALUES = {'0', 'non', 'n', 'no', 'false', 'faux', ''}


class TelecomExternalMapping(models.Model):
    """Correspondance d'une colonne du fichier avec un champ du modèle cible, et sa conversion."""
    _name = 'telecom.external.mapping'
    _inherit = ['telecom.audit.mixin']
    _description = 'Correspondance de colonne'
    _order = 'connector_id, sequence, id'

    _telecom_audit_fields = ('source_column', 'target_field_id', 'required', 'transform', 'date_format',
                             'lookup_field', 'lookup_domain', 'default_value')

    connector_id = fields.Many2one('telecom.connector', string='Connecteur', required=True, ondelete='cascade',
                                   index=True)
    sequence = fields.Integer(default=10)
    source_column = fields.Char(string='Colonne du fichier', required=True)
    target_model_id = fields.Many2one(related='connector_id.target_model_id')
    target_field_id = fields.Many2one(
        'ir.model.fields', string='Champ cible', required=True, ondelete='cascade',
        domain="[('model_id', '=', target_model_id), ('store', '=', True), ('readonly', '=', False), "
               "('ttype', 'in', ['char', 'text', 'integer', 'float', 'monetary', 'boolean', 'date', 'selection', "
               "'many2one'])]")
    field_type = fields.Selection(related='target_field_id.ttype', string='Type')
    required = fields.Boolean(string='Obligatoire')
    transform = fields.Selection(TRANSFORMS, string='Transformation', required=True, default='strip')
    date_format = fields.Char(string='Format de date', default='%d/%m/%Y',
                              help='Format Python des dates du fichier (les dates ISO AAAA-MM-JJ sont toujours lues).')
    lookup_field = fields.Char(string='Rechercher par',
                               help='Champ de l’enregistrement lié servant à le retrouver (ex. reference, code).')
    lookup_domain = fields.Char(
        string='Filtre de recherche',
        help="Condition complémentaire pour retrouver l'enregistrement lié, au format Odoo, "
             "ex. [('state', '=', 'draft')] pour ne viser que le BPU en brouillon.")
    default_value = fields.Char(string='Valeur par défaut')

    @api.constrains('target_field_id', 'lookup_field', 'lookup_domain')
    def _check_lookup(self):
        for mapping in self:
            field = mapping.target_field_id
            if field.ttype == 'many2one':
                comodel = self.env[field.relation]
                if not mapping.lookup_field or mapping.lookup_field not in comodel._fields:
                    raise ValidationError(self.env._(
                        '%(column)s : indiquer le champ de recherche de « %(model)s ».',
                        column=mapping.source_column, model=comodel._description))
            if mapping.lookup_domain:
                try:
                    domain = mapping._lookup_domain()
                    self.env[field.relation].search(domain, limit=1)
                except (ValueError, SyntaxError, TypeError, KeyError, AssertionError) as error:
                    raise ValidationError(self.env._(
                        '%(column)s : filtre de recherche invalide (%(error)s).',
                        column=mapping.source_column, error=error)) from None

    def _lookup_domain(self):
        """Filtre complémentaire : une liste littérale de conditions (aucune expression évaluée)."""
        self.ensure_one()
        if not self.lookup_domain:
            return []
        domain = literal_eval(self.lookup_domain)
        if not isinstance(domain, list):
            raise ValueError(self.env._('une liste de conditions est attendue'))
        return domain

    def _transform_text(self, raw):
        """Transformation du texte (espaces, casse), aussi appliquée aux colonnes clés."""
        self.ensure_one()
        value = raw if raw is not None else ''
        if self.transform != 'none':
            value = value.strip()
        if self.transform == 'upper':
            value = value.upper()
        elif self.transform == 'lower':
            value = value.lower()
        return value

    def _convert(self, raw):
        """Valeur texte du fichier -> valeur du champ cible. Lève ValueError avec un message lisible.

        Les métadonnées du champ sont lues en superutilisateur ; les recherches d'enregistrements liés se font avec
        les droits de l'utilisateur qui importe."""
        self.ensure_one()
        field_meta = self.sudo().target_field_id
        value = self._transform_text(raw)
        if value == '' and self.default_value:
            value = self.default_value
        if value == '':
            if self.required:
                raise ValueError(self.env._('valeur obligatoire manquante'))
            return False
        ftype = self.field_type
        if ftype in ('char', 'text'):
            return value
        if ftype in ('float', 'monetary'):
            try:
                return float(value.replace('\u202f', '').replace(' ', '').replace(',', '.'))
            except ValueError:
                raise ValueError(self.env._('« %(value)s » n’est pas un nombre', value=value)) from None
        if ftype == 'integer':
            try:
                return int(value.replace(' ', ''))
            except ValueError:
                raise ValueError(self.env._('« %(value)s » n’est pas un entier', value=value)) from None
        if ftype == 'boolean':
            if value.lower() in TRUE_VALUES:
                return True
            if value.lower() in FALSE_VALUES:
                return False
            raise ValueError(self.env._('« %(value)s » n’est pas oui / non', value=value))
        if ftype == 'date':
            for fmt in (self.date_format or '%d/%m/%Y', '%Y-%m-%d', '%Y-%m-%d %H:%M:%S'):
                try:
                    return datetime.strptime(value, fmt).date()
                except ValueError:
                    continue
            raise ValueError(self.env._('« %(value)s » n’est pas une date (%(fmt)s)', value=value,
                                        fmt=self.date_format))
        if ftype == 'selection':
            field = self.env[field_meta.model]._fields[field_meta.name]
            selection = dict(field._description_selection(self.env))
            if value in selection:
                return value
            by_label = {label.lower(): key for key, label in selection.items()}
            if value.lower() in by_label:
                return by_label[value.lower()]
            raise ValueError(self.env._('« %(value)s » : valeur inconnue', value=value))
        if ftype == 'many2one':
            comodel = self.env[field_meta.relation]
            records = comodel.search([(self.lookup_field, '=', value)] + self._lookup_domain(), limit=2)
            if not records:
                raise ValueError(self.env._('« %(value)s » introuvable (%(model)s)', value=value,
                                            model=comodel._description))
            if len(records) > 1:
                raise ValueError(self.env._('« %(value)s » ambigu (%(model)s)', value=value,
                                            model=comodel._description))
            return records.id
        raise ValueError(self.env._('type de champ non pris en charge'))
