{
    'name': 'ERP Télécom – Production',
    'summary': 'Déclarations de production au prix du BPU, contrôle, validation, acceptation client, rejets',
    'description': """
Production réalisée sur les affaires de l'ERP Télécom 2027.

* Déclaration de production : affaire, site, intervention, équipe, techniciens, lignes de prestations ;
  numéro PROD-AAAA-NNNNN.
* Prix unitaire repris du BPU de l'affaire et figé sur la ligne (jamais revalorisé ensuite).
* Circuit : brouillon → déclarée → en contrôle → (à corriger) → validée en interne → transmise au client →
  acceptée / rejetée par le client → éligible à facturation → facturée (verrouillée).
* Quantités validées par le contrôle (≤ quantités déclarées), rejets motivés et historisés, preuve d'acceptation
  client (référence ou pièce jointe) quand l'acceptation se fait hors échange de fichiers.
* Montants réservés aux responsables et au contrôle de gestion ; visibilité par agence.

Les exports vers les outils des donneurs d'ordre (FMAPP, COS…) viendront avec les fichiers réels (phase 7).
""",
    'version': '20.0.1.0.1',
    'category': 'Services/ERP Télécom',
    'author': 'ERP Télécom 2027',
    'license': 'Other proprietary',
    'depends': ['telecom_project'],
    'data': [
        'security/ir.access.csv',
        'data/ir_sequence_data.xml',
        'data/telecom_production_rejection_reason_data.xml',
        'wizard/telecom_production_wizard_views.xml',
        'views/telecom_production_views.xml',
        'views/telecom_production_rejection_views.xml',
        'views/project_project_views.xml',
        'views/telecom_production_menus.xml',
    ],
    'installable': True,
}
