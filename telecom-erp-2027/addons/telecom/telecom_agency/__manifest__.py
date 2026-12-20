{
    'name': 'ERP Télécom – Agences et centres de coûts',
    'summary': 'Directions, agences, centres de coûts, affectations et visibilité des données par agence',
    'description': """
Organisation de l'entreprise dans l'ERP Télécom 2027 : une seule société Odoo, plusieurs agences.

* Directions et agences hiérarchisées (une direction regroupe des agences).
* Centres de coûts rattachés à une agence, chacun lié à un compte analytique du plan « Centres de coûts ».
* Agences autorisées et agence par défaut de chaque utilisateur.
* Agence, centre de coûts et catégorie (salarié, intérimaire, sous-traitant) des employés.
* Agences visibles de chaque utilisateur (base des règles de visibilité des modèles natifs).
* Mixin ``telecom.agency.mixin`` : agence et centre de coûts d'un document, cohérence entre les deux,
  base des règles de visibilité par agence des modules métiers.
""",
    'version': '20.0.1.2.0',
    'category': 'Services/ERP Télécom',
    'author': 'ERP Télécom 2027',
    'license': 'Other proprietary',
    'depends': ['telecom_core', 'analytic', 'hr'],
    'data': [
        'security/ir.access.csv',
        'data/analytic_plan_data.xml',
        'views/telecom_agency_views.xml',
        'views/telecom_cost_center_views.xml',
        'views/res_users_views.xml',
        'views/hr_employee_views.xml',
        'views/telecom_agency_menus.xml',
    ],
    'installable': True,
}
