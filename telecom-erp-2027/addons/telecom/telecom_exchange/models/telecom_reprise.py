"""Reprise des données de référence à la mise en service (phase 8).

Ces modèles de fichiers sont ceux de l'ERP (data/reprise/*.csv), pas ceux d'un outil externe : ils ne supposent
aucun format FMAPP, COS, ACT ou comptable. Les connecteurs sont créés en brouillon ; l'administrateur fonctionnel
les relit puis les valide avant le premier import. Chaque import passe par les 12 étapes du moteur (prévisualisation,
contrôles, doublons, simulation, validation, intégration tout ou rien, historique).
"""
import logging

from odoo import api, models
from odoo.tools.misc import file_open

_logger = logging.getLogger(__name__)

# (code, nom, modèle, fichier modèle, colonnes clés, [(colonne, champ, options)])
REPRISE_TEMPLATES = [
    ('REPRISE-TIERS', 'Reprise – clients, fournisseurs, sous-traitants, opérateurs', 'res.partner', 'tiers.csv',
     'Code', [
         ('Code', 'ref', {'required': True, 'transform': 'upper'}),
         ('Nom', 'name', {'required': True}),
         ('TVA intracommunautaire', 'vat', {}),
         ('Adresse', 'street', {}),
         ('Code postal', 'zip', {}),
         ('Ville', 'city', {}),
         ('Pays', 'country_id', {'lookup': 'code', 'default': 'FR', 'transform': 'upper'}),
         ('Courriel', 'email', {}),
         ('Téléphone', 'phone', {}),
         ('Opérateur', 'telecom_is_operator', {'default': 'non'}),
         ('Code opérateur', 'telecom_operator_code', {'transform': 'upper'}),
         ('Sous-traitant', 'telecom_is_subcontractor', {'default': 'non'}),
     ]),
    ('REPRISE-PRESTATIONS', 'Reprise – prestations', 'telecom.service', 'prestations.csv', 'Code', [
        ('Code', 'code', {'required': True, 'transform': 'upper'}),
        ('Libellé', 'name', {'required': True}),
        ("Type d'activité", 'activity_id', {'lookup': 'code', 'transform': 'upper'}),
        ('Description', 'description', {}),
    ]),
    ('REPRISE-BPU', 'Reprise – prix des BPU (BPU en brouillon)', 'telecom.price.line', 'prix_bpu.csv',
     'BPU, Code prestation', [
         ('BPU', 'price_list_id', {'required': True, 'lookup': 'name', 'domain': "[('state', '=', 'draft')]"}),
         ('Code prestation', 'service_id', {'required': True, 'lookup': 'code', 'transform': 'upper'}),
         ('Code client', 'external_code', {}),
         ('Prix unitaire HT', 'price_unit', {'required': True}),
     ]),
    ('REPRISE-COLLABORATEURS', 'Reprise – collaborateurs', 'hr.employee', 'collaborateurs.csv', 'Nom', [
        ('Nom', 'name', {'required': True}),
        ('Agence', 'agency_id', {'required': True, 'lookup': 'code', 'transform': 'upper'}),
        ('Centre de coûts', 'cost_center_id', {'lookup': 'code', 'transform': 'upper'}),
        ('Catégorie', 'telecom_staff_category', {'default': 'employee'}),
        ('Fonction', 'job_title', {}),
        ('Courriel professionnel', 'work_email', {}),
        ("Entreprise d'origine (code)", 'telecom_supplier_id', {'lookup': 'ref', 'transform': 'upper'}),
    ]),
    ('REPRISE-COUTS', 'Reprise – coûts horaires chargés', 'telecom.employee.cost', 'couts_horaires.csv',
     'Collaborateur, Du', [
         ('Collaborateur', 'employee_id', {'required': True, 'lookup': 'name'}),
         ('Coût horaire chargé', 'hourly_cost', {'required': True}),
         ('Du', 'date_start', {'required': True}),
         ('Au', 'date_end', {}),
         ('Commentaire', 'note', {}),
     ]),
    ('REPRISE-SITES', "Reprise – sites des affaires", 'telecom.project.site', 'sites.csv', 'Affaire, Code site', [
        ('Affaire', 'project_id', {'required': True, 'lookup': 'reference', 'transform': 'upper'}),
        ('Code site', 'code', {'required': True, 'transform': 'upper'}),
        ('Nom', 'name', {'required': True}),
        ('Référence opérateur', 'operator_ref', {}),
        ('Adresse', 'street', {}),
        ('Code postal', 'zip', {}),
        ('Ville', 'city', {}),
        ('Latitude', 'latitude', {}),
        ('Longitude', 'longitude', {}),
    ]),
]


class TelecomConnector(models.Model):
    _inherit = 'telecom.connector'

    @api.model
    def _telecom_create_reprise_connectors(self):
        """Crée les connecteurs de reprise absents (idempotent), en brouillon, avec leur fichier modèle."""
        Field = self.env['ir.model.fields']
        created = self.browse()
        for code, name, model, file_name, keys, columns in REPRISE_TEMPLATES:
            if model not in self.env or self.with_context(active_test=False).search_count([('code', '=', code)]):
                continue
            mappings = []
            for sequence, (column, field_name, options) in enumerate(columns, start=1):
                field = Field._get(model, field_name)
                if not field:
                    _logger.info('Reprise %s : champ %s.%s absent, colonne %s ignorée', code, model, field_name, column)
                    continue
                mappings.append((0, 0, {
                    'sequence': sequence, 'source_column': column, 'target_field_id': field.id,
                    'required': options.get('required', False), 'transform': options.get('transform', 'strip'),
                    'lookup_field': options.get('lookup'), 'lookup_domain': options.get('domain'),
                    'default_value': options.get('default'),
                }))
            with file_open(f'telecom_exchange/data/reprise/{file_name}', 'rb') as template:
                sample = self.env['ir.attachment'].create({
                    'name': file_name, 'raw': template.read(), 'mimetype': 'text/csv', 'res_model': self._name})
            created |= self.create({
                'name': name, 'code': code, 'system': 'reprise',
                'target_model_id': self.env['ir.model']._get_id(model),
                'file_format': 'csv', 'csv_delimiter': ';', 'key_columns': keys,
                'on_duplicate': 'skip', 'sample_attachment_ids': [(6, 0, sample.ids)], 'mapping_ids': mappings,
                'note': "Modèle de fichier de l'ERP pour la reprise des données : relire la correspondance, puis "
                        "valider le connecteur avant le premier import (docs/recette/REPRISE_DONNEES.md).",
            })
        if created:
            created.write({'state': 'draft'})
        return created
