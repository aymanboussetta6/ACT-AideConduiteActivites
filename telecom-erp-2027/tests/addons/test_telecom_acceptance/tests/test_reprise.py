"""Recette de la reprise des données (phase 8) : les modèles de fichiers de l'ERP s'importent tels quels, dans
l'ordre de la procédure (docs/recette/REPRISE_DONNEES.md), en passant par les contrôles du moteur d'échange."""
import base64
from datetime import date

from odoo.addons.telecom_exchange.models.telecom_reprise import REPRISE_TEMPLATES
from odoo.tests import TransactionCase, tagged
from odoo.tools.misc import file_open


@tagged('post_install', '-at_install', 'telecom', 'telecom_acceptance')
class TestTelecomReprise(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.admin = cls.env.ref('base.user_admin')
        cls.Connector = cls.env['telecom.connector']

    def connector(self, code):
        return self.Connector.search([('code', '=', code)])

    def run_import(self, code, content=None):
        connector = self.connector(code)
        if content is None:
            content = connector.sample_attachment_ids[:1].raw
        batch = self.env['telecom.import.batch'].with_user(self.admin).create({
            'connector_id': connector.id, 'file': base64.b64encode(content).decode(), 'file_name': f'{code}.csv'})
        batch.action_preview()
        self.assertFalse(batch.error_ids.mapped('message'), code)
        batch.action_import()
        self.assertEqual(batch.state, 'done', code)
        return batch

    def test_templates_match_connectors(self):
        for code, _name, model, file_name, _keys, columns in REPRISE_TEMPLATES:
            with self.subTest(code=code):
                connector = self.connector(code)
                self.assertEqual((connector.state, connector.system, connector.target_model),
                                 ('draft', 'reprise', model))
                with file_open(f'telecom_exchange/data/reprise/{file_name}', 'rb') as template:
                    header = template.read().decode('utf-8-sig').splitlines()[0].split(';')
                self.assertEqual(header, [column for column, _field, _options in columns])
                self.assertEqual(connector.mapping_ids.mapped('source_column'), header, 'aucune colonne ignorée')
        self.assertFalse(self.Connector._telecom_create_reprise_connectors(), 'création idempotente')

    def test_reprise_in_procedure_order(self):
        (self.Connector.search([('system', '=', 'reprise')])).with_user(self.admin).action_validate()
        # 1. Tiers.
        self.run_import('REPRISE-TIERS')
        Partner = self.env['res.partner']
        client = Partner.search([('ref', '=', 'CLI-0001')])
        self.assertEqual((client.name, client.country_id.code), ('Client fictif SAS', 'FR'))
        self.assertTrue(Partner.search([('ref', '=', 'SST-0001')]).telecom_is_subcontractor)
        self.assertEqual(Partner.search([('ref', '=', 'OPE-0001')]).telecom_operator_code, 'OPF')
        # Un second passage du même contenu ne crée pas de doublon (lignes reconnues comme doublons, ignorées).
        template = self.connector('REPRISE-TIERS').sample_attachment_ids.raw.content
        again = self.run_import('REPRISE-TIERS', template + b'\r\n')
        self.assertEqual((again.imported_count, again.line_ids.mapped('state')), (0, ['skipped'] * 3))
        self.assertEqual(Partner.search_count([('ref', '=', 'CLI-0001')]), 1)
        # 2. Prestations, puis 3. prix d'un BPU en brouillon.
        self.run_import('REPRISE-PRESTATIONS')
        service = self.env['telecom.service'].search([('code', '=', 'FO-RACC-EX')])
        self.assertTrue(service.product_id)
        bpu = self.env['telecom.price.list'].create({
            'name': 'BPU Client fictif 2027', 'partner_id': client.id, 'date_start': date(2027, 1, 1)})
        self.run_import('REPRISE-BPU')
        self.assertEqual((bpu.line_ids.service_id, bpu.line_ids.price_unit, bpu.line_ids.external_code),
                         (service, 180.0, 'A01'))
        # 4. Collaborateurs (agence et centre de coûts saisis avant), 5. coûts horaires.
        agency = self.env['telecom.agency'].create({'name': 'Agence exemple', 'code': 'AG01'})
        center = self.env['telecom.cost.center'].create({'name': 'Fibre exemple', 'code': 'AG01-FIB',
                                                         'agency_id': agency.id})
        self.run_import('REPRISE-COLLABORATEURS')
        Employee = self.env['hr.employee']
        technician = Employee.search([('name', '=', 'Technicien Exemple')])
        self.assertEqual((technician.agency_id, technician.cost_center_id, technician.job_title),
                         (agency, center, 'Technicien fibre'))
        external = Employee.search([('name', '=', 'Technicien Sous-traitant Exemple')])
        self.assertEqual((external.telecom_staff_category, external.telecom_supplier_id.ref),
                         ('subcontractor', 'SST-0001'))
        self.run_import('REPRISE-COUTS')
        cost = self.env['telecom.employee.cost'].search([('employee_id', '=', technician.id)])
        self.assertEqual((cost.hourly_cost, cost.date_start), (38.5, date(2027, 1, 1)))
        # 6. Sites d'une affaire existante.
        affair = self.env['project.project'].create({
            'name': 'Affaire reprise', 'telecom_affair_type': 'client', 'partner_id': client.id,
            'agency_id': agency.id})
        template = self.connector('REPRISE-SITES').sample_attachment_ids.raw.decode('utf-8-sig')
        self.run_import('REPRISE-SITES', template.replace('NGT-2027-0001', affair.reference).encode())
        site = self.env['telecom.project.site'].search([('project_id', '=', affair.id)])
        self.assertEqual((site.code, site.city, round(site.latitude, 3)), ('PM-001', 'Rosny-sous-Bois', 48.874))
