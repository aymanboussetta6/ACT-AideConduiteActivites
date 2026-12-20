import base64
import io
import json
from unittest.mock import patch

from odoo.addons.telecom_project.tests.common import TelecomProjectCase
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from ..models import parsers


@tagged('post_install', '-at_install', 'telecom')
class TestTelecomExchange(TelecomProjectCase):
    """Moteur d'échange testé avec un connecteur fictif (sites d'affaires), jamais avec un format FMAPP/COS/ACT."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.affair = cls.create_affair('Affaire import')
        cls.ref = cls.affair.reference
        Field = cls.env['ir.model.fields']

        def field(name):
            return Field._get('telecom.project.site', name).id

        sample = cls.env['ir.attachment'].create({'name': 'exemple_fictif.csv', 'raw': b'Affaire;Code site;Libelle\n'})
        cls.connector = cls.env['telecom.connector'].create({
            'name': 'Démo – sites (fictif)', 'code': 'DEMO', 'system': 'other',
            'target_model_id': cls.env['ir.model']._get_id('telecom.project.site'),
            'key_columns': 'Affaire, Code site',
            'sample_attachment_ids': [(6, 0, sample.ids)],
            'mapping_ids': [
                (0, 0, {'source_column': 'Affaire', 'target_field_id': field('project_id'), 'required': True,
                        'lookup_field': 'reference'}),
                (0, 0, {'source_column': 'Code site', 'target_field_id': field('code'), 'required': True,
                        'transform': 'upper'}),
                (0, 0, {'source_column': 'Libellé', 'target_field_id': field('name'), 'required': True}),
                (0, 0, {'source_column': 'Latitude', 'target_field_id': field('latitude')}),
            ],
        })
        cls.connector.action_start_mapping()
        cls.connector.action_validate()

    def csv(self, *rows, encoding='cp1252'):
        lines = ['Affaire;Code site;Libellé;Latitude'] + [';'.join(row) for row in rows]
        return '\r\n'.join(lines).encode(encoding)

    def batch(self, content, name='sites.csv', user=None):
        Batch = self.env['telecom.import.batch']
        return (Batch.with_user(user) if user else Batch).create({
            'connector_id': self.connector.id, 'file': base64.b64encode(content).decode(), 'file_name': name})

    def sites(self):
        return self.env['telecom.project.site'].search([('project_id', '=', self.affair.id)])

    def test_waiting_connectors(self):
        """Les connecteurs FMAPP, COS, ACT et comptabilité attendent des fichiers réels : aucun import possible."""
        for xmlid in ('connector_fmapp', 'connector_cos', 'connector_act', 'connector_accounting'):
            connector = self.env.ref(f'telecom_exchange.{xmlid}')
            self.assertEqual(connector.state, 'waiting')
            self.assertFalse(connector.mapping_ids or connector.target_model_id)
            with self.assertRaises(UserError):
                connector.action_validate()
            with self.assertRaises(UserError):
                connector.action_start_mapping()  # pas de fichier d'exemple réel
            with self.assertRaises(UserError):
                self.env['telecom.import.batch'].create({
                    'connector_id': connector.id, 'file': base64.b64encode(b'x').decode()})

    def test_preview_errors_then_import(self):
        bad = self.batch(self.csv(
            [self.ref, 'pm-01', 'Point de mutualisation 1', '43,2965'],
            [self.ref, 'PM-02', 'Point de mutualisation 2', ''],
            [self.ref, 'PM-01', 'Doublon de la ligne 2', ''],
            ['NGT-0000-9999', 'PM-03', 'Affaire inconnue', ''],
            [self.ref, 'PM-04', '', 'abc'],
        ))
        bad.action_preview()
        self.assertEqual(bad.state, 'previewed')
        self.assertEqual(bad.detected_format, 'csv')
        self.assertEqual((bad.line_count, bad.valid_count, bad.error_count), (5, 2, 3))
        messages = ' '.join(bad.error_ids.mapped('message'))
        self.assertIn('doublon dans le fichier', messages)
        self.assertIn('introuvable', messages)
        self.assertIn('valeur obligatoire manquante', messages)
        self.assertIn('n’est pas un nombre', messages)
        self.assertIn(b'Anomalie', bad.error_report.content)
        with self.assertRaises(UserError):
            bad.action_import()  # rien d'intégré partiellement
        self.assertFalse(self.sites())

        good = self.batch(self.csv([self.ref, 'pm-01', 'Point de mutualisation 1', '43,2965'],
                                   [self.ref, 'PM-02', 'Point de mutualisation 2', '']))
        good.action_preview()
        self.assertFalse(good.error_ids)
        self.assertFalse(self.sites(), 'la prévisualisation ne crée rien')
        good.action_import()
        self.assertEqual(good.state, 'done')
        sites = self.sites()
        self.assertEqual(sorted(sites.mapped('code')), ['PM-01', 'PM-02'])
        self.assertAlmostEqual(sites.filtered(lambda s: s.code == 'PM-01').latitude, 43.2965)
        refs = self.env['telecom.external.reference'].search([('connector_id', '=', self.connector.id)])
        self.assertEqual(sorted(refs.mapped('external_key')), [f'{self.ref}|PM-01', f'{self.ref}|PM-02'])
        self.assertEqual(good.log_ids.mapped('operation'), ['import', 'preview', 'upload'])
        with self.assertRaises(UserError):
            good.unlink()

        again = self.batch(self.csv([self.ref, 'pm-01', 'Point de mutualisation 1', '43,2965'],
                                    [self.ref, 'PM-02', 'Point de mutualisation 2', '']))
        self.assertEqual(again.same_file_batch_id, good, 'même fichier déjà intégré')
        again.action_preview()
        self.assertEqual(again.duplicate_count, 2)
        with self.assertRaises(UserError):
            again.action_import()

        self.connector.on_duplicate = 'update'
        update = self.batch(self.csv([self.ref, 'PM-02', 'PM 2 renommé', ''], [self.ref, 'PM-05', 'Nouveau', '']))
        update.action_preview()
        self.assertEqual((update.duplicate_count, update.valid_count), (1, 1))
        update.action_import()
        self.assertEqual(update.imported_count, 2)
        self.assertEqual(self.sites().filtered(lambda s: s.code == 'PM-02').name, 'PM 2 renommé')
        self.assertEqual(len(self.sites()), 3)

    def test_formats(self):
        """Même contenu en XLSX, JSON et XML : détection du format et mêmes lignes."""
        import openpyxl  # noqa: PLC0415
        workbook = openpyxl.Workbook()
        sheet = workbook.active
        sheet.append(['Affaire', 'Code site', 'Libellé', 'Latitude'])
        sheet.append([self.ref, 'X-1', 'Site XLSX', 43.5])
        buffer = io.BytesIO()
        workbook.save(buffer)
        records = [{'Affaire': self.ref, 'Code site': 'J-1', 'Libellé': 'Site JSON', 'Latitude': 43.6}]
        payloads = {
            'xlsx': buffer.getvalue(),
            'json': json.dumps({'sites': records}).encode(),
            'xml': (f'<?xml version="1.0"?><export><site><Affaire>{self.ref}</Affaire><Code_site>M-1</Code_site>'
                    '<Libelle>Site XML</Libelle></site></export>').encode(),
        }
        self.connector.record_path = 'sites'
        batch = self.batch(payloads['json'], 'sites.json')
        batch.action_preview()
        self.assertEqual((batch.detected_format, batch.valid_count), ('json', 1))
        self.connector.record_path = False
        batch = self.batch(payloads['xlsx'], 'sites.xlsx')
        batch.action_preview()
        self.assertEqual((batch.detected_format, batch.valid_count), ('xlsx', 1))
        batch = self.batch(payloads['xml'], 'sites.xml')
        batch.action_preview()
        self.assertEqual(batch.detected_format, 'xml')
        self.assertIn('colonnes absentes', batch.error_ids.message, 'colonnes XML différentes : signalé, rien inventé')
        columns, rows = parsers.parse_xml(payloads['xml'], 'site')
        self.assertEqual(columns, ['Affaire', 'Code_site', 'Libelle'])
        self.connector.file_format = 'csv'
        batch = self.batch(payloads['json'], 'sites.json')
        batch.action_preview()
        self.assertIn('attendu', batch.error_ids.message)

    def test_lookup_domain(self):
        """Le filtre de recherche est une liste littérale de conditions sur des champs existants."""
        mapping = self.connector.mapping_ids.filtered(lambda m: m.source_column == 'Affaire')
        for bad in ("__import__('os').system('id')", "[('champ_inconnu', '=', 1)]", "('state', '=', 'x')"):
            with self.assertRaises(ValidationError), self.env.cr.savepoint():
                mapping.lookup_domain = bad
        mapping.lookup_domain = "[('telecom_state', '=', 'cancelled')]"
        batch = self.batch(self.csv([self.ref, 'F-1', 'Filtré', '']))
        batch.action_preview()
        self.assertEqual(batch.error_count, 1, "l'affaire n'est pas annulée : introuvable avec ce filtre")

    def test_xml_external_entities_ignored(self):
        content = (b'<?xml version="1.0"?><!DOCTYPE r [<!ENTITY x SYSTEM "file:///etc/passwd">]>'
                   b'<r><site><Affaire>&x;</Affaire></site></r>')
        _columns, rows = parsers.parse_xml(content)
        self.assertNotIn('root:', rows[0][1].get('Affaire', ''))

    def test_model_rules_checked_in_preview(self):
        """Étape 6 : les règles du modèle cible (code de site unique dans l'affaire) sont vérifiées par simulation."""
        self.env['telecom.project.site'].create({'project_id': self.affair.id, 'code': 'PM-09', 'name': 'Existant'})
        batch = self.batch(self.csv([self.ref, 'PM-09', 'Saisi à la main avant', ''], [self.ref, 'PM-10', 'Ok', '']))
        batch.action_preview()
        self.assertEqual((batch.valid_count, batch.error_count), (1, 1))
        self.assertEqual(len(self.sites()), 1, 'la simulation ne laisse rien en base')

    def test_import_is_all_or_nothing(self):
        batch = self.batch(self.csv([self.ref, 'T-1', 'Un', ''], [self.ref, 'T-2', 'Deux', '']))
        batch.action_preview()
        Site = type(self.env['telecom.project.site'])
        original = Site.create
        calls = []

        def failing_create(records, vals_list):
            calls.append(vals_list)
            if len(calls) == 2:
                raise ValidationError('panne simulée')
            return original(records, vals_list)

        with patch.object(Site, 'create', failing_create):
            self.assertFalse(batch.action_import() and batch.state == 'done')
        self.assertEqual(batch.state, 'failed')
        self.assertFalse(self.sites(), 'aucune ligne intégrée')
        self.assertFalse(self.env['telecom.external.reference'].search([('batch_id', '=', batch.id)]))
        self.assertEqual(batch.log_ids[0].operation, 'failure')
        batch.action_retry()
        batch.action_import()
        self.assertEqual(len(self.sites()), 2)

    def test_access_and_export(self):
        with self.assertRaises(AccessError):
            self.batch(self.csv([self.ref, 'A-1', 'Un', '']), user=self.user_pm_mrs)
        batch = self.batch(self.csv([self.ref, 'A-1', 'Un', '']), user=self.user_dir_sud)
        batch.action_preview()
        batch.action_import()
        with self.assertRaises(AccessError):
            self.connector.with_user(self.user_dir_sud).write({'key_columns': 'Code site'})
        with self.assertRaises(UserError):
            batch.log_ids[0].unlink()

        export = self.env['telecom.export.batch'].with_user(self.user_dir_sud).create({
            'connector_id': self.connector.id, 'domain': f"[('project_id', '=', {self.affair.id})]"})
        export.action_generate()
        content = export.file.content.decode('utf-8-sig')
        self.assertIn('Affaire;Code site;Libellé;Latitude', content)
        self.assertIn(f'{self.ref};A-1;Un', content)
