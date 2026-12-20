{
    'name': 'ERP Télécom – Documents',
    'summary': 'Justificatifs des affaires et de la production : photos, comptes rendus, DOE, PV, versions',
    'description': """
Documents techniques et justificatifs de l'ERP Télécom 2027.

* Types de documents configurables (photos, compte rendu d'intervention, DOE, PV de réception, plans…),
  avec leur niveau de rattachement : affaire, site ou déclaration de production.
* Document rattaché à une affaire, et selon le cas à un site, une intervention ou une déclaration de production ;
  visibilité par agence (celle de l'affaire).
* Versions : un fichier déposé ne se modifie pas, il est remplacé par une nouvelle version ; les versions remplacées
  restent consultables et ne se suppriment pas.
* Justificatifs exigés à la validation interne d'une déclaration, pour les types marqués « requis » (éventuellement
  limités à certains types d'activité). Aucun type n'est requis par défaut : c'est un choix de l'entreprise.
* Justificatifs d'une déclaration validée (ou au-delà) figés ; la reprise en correction les rouvre.
""",
    'version': '20.0.1.0.0',
    'category': 'Services/ERP Télécom',
    'author': 'ERP Télécom 2027',
    'license': 'Other proprietary',
    'depends': ['telecom_production'],
    'data': [
        'security/ir.access.csv',
        'data/telecom_document_type_data.xml',
        'views/telecom_document_type_views.xml',
        'views/telecom_document_views.xml',
        'views/telecom_production_views.xml',
        'views/project_project_views.xml',
        'views/telecom_document_menus.xml',
    ],
    'installable': True,
}
