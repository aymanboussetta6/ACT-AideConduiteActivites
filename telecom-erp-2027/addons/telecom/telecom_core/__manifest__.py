{
    'name': 'ERP Télécom – Socle',
    'summary': "Socle commun de l'ERP Télécom : groupes, audit, workflow, numérotation, référentiels",
    'description': """
Socle commun des modules ERP Télécom 2027.

* Groupes utilisateurs (collaborateur, responsable d'affaires, directeur des opérations,
  direction générale, contrôle de gestion, administrateur fonctionnel).
* Journal d'audit inaltérable (``telecom.audit.log``) et mixin d'historisation.
* Mixin de workflow : transitions autorisées, états verrouillés, suppression contrôlée.
* Mixin de numérotation automatique par séquence (ex. NGT-2027-0001).
* Référentiel des types d'activités.
""",
    'version': '20.0.1.0.0',
    'category': 'Services/ERP Télécom',
    'author': 'ERP Télécom 2027',
    'license': 'Other proprietary',
    'depends': ['base', 'web'],
    'data': [
        'security/telecom_security.xml',
        'security/ir.access.csv',
        'data/telecom_activity_data.xml',
        'views/telecom_activity_views.xml',
        'views/telecom_audit_log_views.xml',
        'views/telecom_menus.xml',
    ],
    'application': True,
    'installable': True,
}
