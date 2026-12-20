import base64
import csv
import hashlib
import io
import json
import logging

from odoo import api, fields, models
from odoo.addons.telecom_core.models.telecom_workflow_mixin import CTX_TRANSITION
from odoo.exceptions import UserError
from odoo.tools import mute_logger

from . import parsers

_logger = logging.getLogger(__name__)

LINE_STATES = [
    ('valid', 'Valide'),
    ('error', 'En erreur'),
    ('duplicate', 'Déjà importée'),
    ('imported', 'Intégrée'),
    ('updated', 'Mise à jour'),
    ('skipped', 'Ignorée'),
]


class _DryRun(Exception):
    """Interrompt volontairement la simulation d'une ligne (annulation du point de sauvegarde)."""


class TelecomImportBatch(models.Model):
    """Lot d'import : un fichier, de son dépôt à son intégration, conservé avec son historique."""
    _name = 'telecom.import.batch'
    _inherit = ['telecom.reference.mixin', 'telecom.workflow.mixin']
    _description = 'Lot d’import'
    _order = 'id desc'
    _rec_name = 'reference'

    _telecom_sequence_code = 'telecom.import.batch'
    _telecom_audit_fields = ('connector_id', 'file_name')
    _telecom_state_transitions = {
        'draft': ('previewed', 'cancelled'),
        'previewed': ('done', 'failed', 'cancelled'),
        'failed': ('previewed', 'cancelled'),
    }
    _telecom_locked_states = ('done', 'cancelled')
    _telecom_locked_writable_fields = ('note',)
    _telecom_deletable_states = ('draft',)

    connector_id = fields.Many2one('telecom.connector', string='Système source', required=True, index=True,
                                   ondelete='restrict', domain=[('state', '!=', 'waiting')])
    target_model = fields.Char(related='connector_id.target_model')
    file = fields.Binary(string='Fichier', attachment=True, required=True, copy=False)
    file_name = fields.Char(string='Nom du fichier', copy=False)
    checksum = fields.Char(string='Empreinte SHA-256', readonly=True, copy=False, index=True)
    detected_format = fields.Selection(parsers.FORMATS, string='Format détecté', readonly=True, copy=False)
    state = fields.Selection([
        ('draft', 'Fichier déposé'),
        ('previewed', 'Prévisualisé'),
        ('done', 'Intégré'),
        ('failed', 'Échec de l’intégration'),
        ('cancelled', 'Annulé'),
    ], string='État', default='draft', required=True, readonly=True, copy=False, index=True)
    line_ids = fields.One2many('telecom.import.line', 'batch_id', string='Lignes', readonly=True)
    error_ids = fields.One2many('telecom.integration.error', 'batch_id', string='Anomalies', readonly=True)
    log_ids = fields.One2many('telecom.sync.log', 'import_batch_id', string='Historique', readonly=True)
    line_count = fields.Integer(string='Lignes lues', compute='_compute_counts', store=True)
    valid_count = fields.Integer(string='Valides', compute='_compute_counts', store=True)
    error_count = fields.Integer(string='En erreur', compute='_compute_counts', store=True)
    duplicate_count = fields.Integer(string='Doublons', compute='_compute_counts', store=True)
    imported_count = fields.Integer(string='Intégrées', compute='_compute_counts', store=True)
    same_file_batch_id = fields.Many2one('telecom.import.batch', string='Fichier déjà reçu dans',
                                         compute='_compute_same_file_batch_id')
    previewed_by_id = fields.Many2one('res.users', string='Prévisualisé par', readonly=True, copy=False)
    imported_by_id = fields.Many2one('res.users', string='Intégré par', readonly=True, copy=False)
    import_date = fields.Datetime(string='Intégré le', readonly=True, copy=False)
    error_report = fields.Binary(string='Rapport d’erreurs', attachment=True, readonly=True, copy=False)
    error_report_name = fields.Char(readonly=True, copy=False)
    note = fields.Text(string='Commentaire')

    @api.depends('line_ids.state')
    def _compute_counts(self):
        for batch in self:
            states = batch.line_ids.mapped('state')
            batch.line_count = len(states)
            batch.valid_count = states.count('valid')
            batch.error_count = states.count('error')
            batch.duplicate_count = states.count('duplicate')
            batch.imported_count = states.count('imported') + states.count('updated')

    @api.depends('checksum', 'connector_id')
    def _compute_same_file_batch_id(self):
        for batch in self:
            batch.same_file_batch_id = self.search([
                ('checksum', '=', batch.checksum), ('connector_id', '=', batch.connector_id.id),
                ('state', '=', 'done'), ('id', '!=', batch._origin.id or 0)], limit=1) if batch.checksum else False

    # --- Dépôt ------------------------------------------------------------------------------

    def _content(self):
        self.ensure_one()
        value = self.file
        return value.content if hasattr(value, 'content') else base64.b64decode(value or b'')

    @api.model_create_multi
    def create(self, vals_list):
        batches = super().create(vals_list)
        for batch in batches:
            if batch.connector_id.state == 'waiting':
                raise UserError(self.env._(
                    '%(connector)s attend ses fichiers d’exemple réels : aucun import avant que sa correspondance '
                    'soit établie.', connector=batch.connector_id.name))
            batch.with_context(**{CTX_TRANSITION: True}).checksum = hashlib.sha256(batch._content()).hexdigest()
            self.env['telecom.sync.log']._log('upload', 'success', batch.file_name or '', batch.connector_id, batch)
        return batches

    # --- Étapes 3 à 8 : lecture, correspondance, contrôles, doublons, rapport ----------------

    def action_preview(self):
        for batch in self:
            batch._preview()
        return True

    def _preview(self):
        self.ensure_one()
        connector = self.connector_id
        Line, Error = self.env['telecom.import.line'], self.env['telecom.integration.error']
        self.line_ids.sudo().with_context(**{CTX_TRANSITION: True}).unlink()
        self.error_ids.sudo().unlink()
        content = self._content()
        detected = parsers.detect_format(content, self.file_name or '')
        errors = []
        rows, columns = [], []
        if connector.file_format not in ('auto', detected):
            errors.append(self.env._('format %(found)s reçu, %(expected)s attendu', found=detected,
                                     expected=connector.file_format))
        else:
            try:
                columns, rows = parsers.parse(content, detected, encoding=connector.encoding or None,
                                              delimiter=connector.csv_delimiter or None,
                                              header_row=connector.header_row, record_path=connector.record_path)
            except parsers.ParseError as error:
                errors.append(str(error))
        missing = [m.source_column for m in connector.mapping_ids if m.source_column not in columns] if rows else []
        missing += [c for c in connector.key_column_list() if c not in columns and c not in missing] if rows else []
        if missing:
            errors.append(self.env._('colonnes absentes : %(columns)s', columns=', '.join(missing)))
        if errors or not connector.mapping_ids or not connector.target_model:
            if not connector.mapping_ids or not connector.target_model:
                errors.append(self.env._('le connecteur n’a pas de correspondance de colonnes'))
            Error.create([{'batch_id': self.id, 'message': message} for message in errors])
            rows = []
        line_vals, seen = [], {}
        references = self._existing_references()
        for number, row in rows:
            line_vals.append(self._check_row(number, row, seen, references))
        lines = Line.create(line_vals)
        Error.create([{'batch_id': self.id, 'line_id': line.id, 'row_number': line.row_number, 'message': message}
                      for line in lines for message in json.loads(line.messages or '[]')])
        self._dry_run(lines.filtered(lambda line: line.state == 'valid'))
        if self.state != 'previewed':
            self.telecom_set_state('previewed')
        self.with_context(**{CTX_TRANSITION: True}).write({
            'detected_format': detected, 'previewed_by_id': self.env.uid})
        self._make_error_report()
        result = 'failure' if self.error_ids and not lines else 'warning' if self.error_ids or self.duplicate_count \
            else 'success'
        self.env['telecom.sync.log']._log('preview', result, self.env._(
            '%(lines)s ligne(s) lue(s), %(valid)s valide(s), %(errors)s en erreur, %(duplicates)s doublon(s)',
            lines=self.line_count, valid=self.valid_count, errors=self.error_count,
            duplicates=self.duplicate_count), connector, self)

    def _existing_references(self):
        connector = self.connector_id
        refs = self.env['telecom.external.reference'].sudo().search([
            ('connector_id', '=', connector.id), ('res_model', '=', connector.target_model)])
        return {ref.external_key: ref for ref in refs if ref._record()}

    def _check_row(self, number, row, seen, references):
        connector = self.connector_id
        messages, values = [], {}
        mappings = connector.mapping_ids
        for mapping in mappings:
            field_meta = mapping.sudo().target_field_id
            try:
                value = mapping._convert(row.get(mapping.source_column))
            except ValueError as error:
                messages.append(f'{mapping.source_column} : {error}')
                continue
            if value is not False or field_meta.ttype == 'boolean':
                values[field_meta.name] = value
        key_parts = []
        for column in connector.key_column_list():
            mapping = mappings.filtered(lambda m, column=column: m.source_column == column)[:1]
            raw = row.get(column, '')
            key_parts.append(mapping._transform_text(raw) if mapping else raw.strip())
        key = '|'.join(key_parts)
        state = 'valid'
        if not all(key_parts):
            messages.append(self.env._('clé incomplète (%(columns)s)', columns=connector.key_columns))
        elif key in seen:
            messages.append(self.env._('doublon dans le fichier (ligne %(line)s)', line=seen[key]))
        else:
            seen[key] = number
        if messages:
            state = 'error'
        elif key in references:
            state = 'duplicate'
        return {
            'batch_id': self.id, 'row_number': number, 'external_key': key, 'state': state,
            'raw_data': json.dumps(row, ensure_ascii=False),
            'values_data': json.dumps(values, ensure_ascii=False, default=str),
            'messages': json.dumps(messages, ensure_ascii=False),
            'res_id': references[key].res_id if key in references else False,
        }

    def _dry_run(self, lines):
        """Étape 6 : chaque ligne valide est créée puis annulée, pour révéler les contrôles du modèle cible."""
        Model = self.env[self.connector_id.target_model]
        Error = self.env['telecom.integration.error']
        for line in lines:
            try:
                # Les violations SQL attendues pendant la simulation ne doivent pas polluer le journal serveur.
                with mute_logger('odoo.sql_db'), self.env.cr.savepoint():
                    Model.create(line._target_values())
                    self.env.flush_all()
                    raise _DryRun
            except _DryRun:
                pass
            except Exception as error:  # noqa: BLE001 – toute erreur du modèle cible devient une anomalie de ligne
                message = error.args[0] if error.args else error
                line.with_context(**{CTX_TRANSITION: True}).write({
                    'state': 'error', 'messages': json.dumps([str(message)], ensure_ascii=False)})
                Error.create({'batch_id': self.id, 'line_id': line.id, 'row_number': line.row_number,
                              'message': str(message)})
            finally:
                self.env.invalidate_all()

    def _make_error_report(self):
        if not self.error_ids:
            self.with_context(**{CTX_TRANSITION: True}).write({'error_report': False, 'error_report_name': False})
            return
        buffer = io.StringIO()
        writer = csv.writer(buffer, delimiter=';')
        writer.writerow(['Ligne', 'Clé', 'Anomalie'])
        for error in self.error_ids.sorted(lambda e: (e.row_number, e.id)):
            writer.writerow([error.row_number or '', error.line_id.external_key or '', error.message])
        self.with_context(**{CTX_TRANSITION: True}).write({
            'error_report': base64.b64encode(buffer.getvalue().encode('utf-8-sig')).decode(),
            'error_report_name': f'{self.reference}_anomalies.csv',
        })

    # --- Étapes 9 et 10 : validation par l'utilisateur, intégration tout ou rien -------------

    def action_import(self):
        for batch in self:
            batch._import()
        return True

    def _import(self):
        self.ensure_one()
        connector = self.connector_id
        if self.state != 'previewed':
            raise UserError(self.env._('Prévisualiser le fichier avant de l’intégrer.'))
        if connector.state != 'validated':
            raise UserError(self.env._(
                '%(connector)s n’est pas validé : sa correspondance doit être établie sur des fichiers réels et '
                'validée avant toute intégration.', connector=connector.name))
        if self.error_count or not self.line_count:
            raise UserError(self.env._(
                '%(batch)s : corriger le fichier (%(errors)s ligne(s) en erreur) puis le déposer de nouveau. '
                'Rien n’est intégré partiellement.', batch=self.display_name, errors=self.error_count))
        if self.same_file_batch_id:
            raise UserError(self.env._('Ce fichier a déjà été intégré (%(batch)s).',
                                       batch=self.same_file_batch_id.display_name))
        Model = self.env[connector.target_model]
        Reference = self.env['telecom.external.reference'].sudo()
        lines = self.line_ids.filtered(lambda line: line.state in ('valid', 'duplicate'))
        results = {}
        try:
            with self.env.cr.savepoint():
                for line in lines:
                    if line.state == 'duplicate':
                        if connector.on_duplicate == 'update' and line.res_id:
                            Model.browse(line.res_id).write(line._target_values())
                            results[line.id] = ('updated', line.res_id)
                        else:
                            results[line.id] = ('skipped', line.res_id)
                        continue
                    record = Model.create(line._target_values())
                    Reference.create({'connector_id': connector.id, 'external_key': line.external_key,
                                      'res_model': connector.target_model, 'res_id': record.id,
                                      'batch_id': self.id})
                    results[line.id] = ('imported', record.id)
                self.env.flush_all()
        except Exception as error:  # noqa: BLE001 – échec : rien n'est intégré, l'échec est historisé
            self.env.invalidate_all()
            _logger.info('Import %s annulé : %s', self.reference, error)
            self.telecom_set_state('failed', comment=str(error))
            self.env['telecom.sync.log']._log('failure', 'failure', str(error), connector, self)
            return False
        for line in lines:
            state, res_id = results[line.id]
            line.with_context(**{CTX_TRANSITION: True}).write({'state': state, 'res_id': res_id})
        self.telecom_set_state('done')
        self.with_context(**{CTX_TRANSITION: True}).write({
            'imported_by_id': self.env.uid, 'import_date': fields.Datetime.now()})
        self.env['telecom.sync.log']._log('import', 'success', self.env._(
            '%(count)s enregistrement(s) intégré(s) ou mis à jour', count=self.imported_count), connector, self)
        return True

    def action_retry(self):
        """Après un échec : nouvelle prévisualisation (le fichier ou les données de référence ont pu changer)."""
        for batch in self:
            batch._preview()
        return True

    def action_cancel(self):
        for batch in self:
            batch.telecom_set_state('cancelled')
            self.env['telecom.sync.log']._log('cancel', 'success', '', batch.connector_id, batch)
        return True


class TelecomImportLine(models.Model):
    _name = 'telecom.import.line'
    _description = 'Ligne importée'
    _order = 'batch_id, row_number'

    batch_id = fields.Many2one('telecom.import.batch', string='Lot', required=True, index=True, ondelete='cascade')
    row_number = fields.Integer(string='Ligne du fichier', readonly=True)
    external_key = fields.Char(string='Clé', readonly=True, index=True)
    state = fields.Selection(LINE_STATES, string='État', readonly=True, index=True)
    raw_data = fields.Text(string='Données lues', readonly=True)
    values_data = fields.Text(string='Valeurs à intégrer', readonly=True)
    messages = fields.Text(string='Anomalies (JSON)', readonly=True)
    message = fields.Char(string='Anomalies', compute='_compute_message')
    res_id = fields.Integer(string='Enregistrement', readonly=True)

    def _compute_message(self):
        for line in self:
            line.message = ' ; '.join(json.loads(line.messages or '[]'))

    def _target_values(self):
        self.ensure_one()
        return json.loads(self.values_data or '{}')

    def write(self, vals):
        if not self.env.context.get(CTX_TRANSITION):
            raise UserError(self.env._('Une ligne importée ne se modifie pas : corriger le fichier.'))
        return super().write(vals)

    def unlink(self):
        if not self.env.context.get(CTX_TRANSITION) and self.batch_id.filtered(lambda b: b.state != 'draft'):
            raise UserError(self.env._('Les lignes d’un lot prévisualisé ou intégré sont conservées.'))
        return super().unlink()


class TelecomIntegrationError(models.Model):
    _name = 'telecom.integration.error'
    _description = 'Anomalie d’échange'
    _order = 'batch_id, row_number, id'

    batch_id = fields.Many2one('telecom.import.batch', string='Lot', required=True, index=True, ondelete='cascade')
    line_id = fields.Many2one('telecom.import.line', string='Ligne', index=True, ondelete='cascade')
    row_number = fields.Integer(string='Ligne du fichier')
    message = fields.Text(string='Anomalie', required=True)
