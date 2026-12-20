{
    'name': 'ERP Télécom – Imports et exports',
    'summary': 'Moteur d’échange : connecteurs, mapping, prévisualisation, doublons, rapport d’erreurs, '
               'intégration transactionnelle, historique',
    'description': """
Moteur d'échange universel de l'ERP Télécom 2027 (cahier des charges § 11).

1. Sélection du système source (connecteur) ; 2. dépôt du fichier ; 3. détection du format (CSV, XLSX, XML, JSON) ;
4. correspondance des colonnes ; 5. prévisualisation ; 6. validation des données (types, obligatoires, références,
contrôles du modèle cible en simulation) ; 7. détection des doublons (dans le fichier, déjà importés, fichier déjà
reçu) ; 8. rapport d'erreurs ; 9. validation par l'utilisateur ; 10. intégration en une seule transaction (tout ou
rien) ; 11. archivage du fichier ; 12. historique de chaque opération.

Les connecteurs FMAPP, COS, ACT et logiciel comptable sont créés **en attente de fichiers réels** : aucun format
n'est supposé, aucun import n'est possible tant que leur correspondance n'a pas été établie sur des fichiers réels
et validée. Les modèles métier ne dépendent pas du transport : une future API REST alimentera le même moteur.

Connecteurs de reprise (mise en service) : modèles de fichiers de l'ERP pour les tiers, prestations, prix des BPU,
collaborateurs, coûts horaires et sites, créés en brouillon (data/reprise/*.csv).
""",
    'version': '20.0.1.1.0',
    'category': 'Services/ERP Télécom',
    'author': 'ERP Télécom 2027',
    'license': 'Other proprietary',
    'depends': ['telecom_timesheet', 'telecom_purchase'],
    'data': [
        'security/ir.access.csv',
        'data/telecom_exchange_data.xml',
        'data/telecom_reprise_data.xml',
        'views/telecom_connector_views.xml',
        'views/telecom_import_batch_views.xml',
        'views/telecom_export_batch_views.xml',
        'views/telecom_sync_log_views.xml',
        'views/telecom_exchange_menus.xml',
    ],
    'installable': True,
}
