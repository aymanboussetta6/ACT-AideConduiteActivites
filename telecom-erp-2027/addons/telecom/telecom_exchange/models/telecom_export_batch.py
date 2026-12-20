import base64
import csv
import io
import json

from odoo import fields, models
from odoo.exceptions import UserError
from odoo.tools.safe_eval import safe_eval


class TelecomExportBatch(models.Model):
    """Lot d'export : enregistrements du modèle du connecteur, colonnes de sa correspondance (format générique,
    en attendant les formats réels des systèmes destinataires)."""
    _name = 'telecom.export.batch'
    _inherit = ['telecom.reference.mixin', 'telecom.audit.mixin']
    _description = 'Lot d’export'
    _order = 'id desc'
    _rec_name = 'reference'

    _telecom_sequence_code = 'telecom.export.batch'

    connector_id = fields.Many2one('telecom.connector', string='Système destinataire', required=True,
                                   ondelete='restrict', domain=[('state', '=', 'validated')])
    file_format = fields.Selection([('csv', 'CSV'), ('json', 'JSON')], string='Format', required=True,
                                   default='csv')
    domain = fields.Char(string='Filtre', default='[]')
    state = fields.Selection([('draft', 'Brouillon'), ('generated', 'Généré')], string='État', default='draft',
                             readonly=True, copy=False)
    record_count = fields.Integer(string='Enregistrements', readonly=True, copy=False)
    file = fields.Binary(string='Fichier', attachment=True, readonly=True, copy=False)
    file_name = fields.Char(readonly=True, copy=False)
    log_ids = fields.One2many('telecom.sync.log', 'export_batch_id', string='Historique', readonly=True)

    def _value(self, record, mapping):
        value = record[mapping.sudo().target_field_id.name]
        if mapping.field_type == 'many2one':
            return value[mapping.lookup_field] if value else ''
        if mapping.field_type == 'date':
            return value.strftime(mapping.date_format or '%Y-%m-%d') if value else ''
        if mapping.field_type == 'boolean':
            return '1' if value else '0'
        return '' if value is False else value

    def action_generate(self):
        for batch in self:
            connector = batch.connector_id
            if connector.state != 'validated':
                raise UserError(self.env._('%(connector)s n’est pas validé.', connector=connector.name))
            if batch.state != 'draft':
                raise UserError(self.env._('Ce lot est déjà généré.'))
            records = self.env[connector.target_model].search(safe_eval(batch.domain or '[]'))
            mappings = connector.mapping_ids
            rows = [{m.source_column: batch._value(record, m) for m in mappings} for record in records]
            if batch.file_format == 'json':
                content = json.dumps(rows, ensure_ascii=False, indent=2, default=str).encode()
            else:
                buffer = io.StringIO()
                writer = csv.DictWriter(buffer, fieldnames=mappings.mapped('source_column'),
                                        delimiter=connector.csv_delimiter or ';')
                writer.writeheader()
                writer.writerows(rows)
                content = buffer.getvalue().encode('utf-8-sig')
            batch.write({
                'state': 'generated', 'record_count': len(records),
                'file': base64.b64encode(content).decode(),
                'file_name': f'{batch.reference}.{batch.file_format}',
            })
            self.env['telecom.sync.log']._log('export', 'success', self.env._(
                '%(count)s enregistrement(s) exporté(s)', count=len(records)), connector, export_batch=batch)
        return True
