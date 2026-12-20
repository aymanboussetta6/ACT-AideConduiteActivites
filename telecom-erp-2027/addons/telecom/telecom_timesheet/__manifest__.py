{
    'name': 'ERP Télécom – Pointage',
    'summary': 'Pointage des heures par affaire, validation, coûts horaires historisés, heures supplémentaires',
    'description': """
Pointage des heures de l'ERP Télécom 2027, sur les lignes de temps natives d'Odoo (décision D1).

* Heures saisies par affaire, avec intervention, site, type d'activité, heure de début, de fin et pause
  (passage de minuit accepté pour le travail de nuit) ; durée calculée.
* Circuit : brouillon → soumis → validé (verrouillé) ou refusé (à corriger puis resoumettre).
* Validation par les responsables d'affaires, jamais de ses propres heures (sauf direction générale) ;
  une ligne validée n'est validée qu'une fois et ne se modifie plus.
* Correction d'une ligne validée par contre-ligne (heures négatives, même coût) et nouvelle ligne à saisir :
  la trace reste.
* Coût horaire chargé par employé et par période (sans chevauchement) ; le coût d'une ligne est figé à sa
  saisie : un nouveau tarif ne revalorise pas les anciennes heures. Les tarifs sont réservés au contrôle de
  gestion et à la direction.
* Heures et coût de main-d'œuvre sur l'affaire ; imputation au centre de coûts de l'affaire.
* Heures supplémentaires identifiées par semaine au-delà de la durée hebdomadaire de la société (35 h par
  défaut, à confirmer avec les règles RH).
""",
    'version': '20.0.1.0.0',
    'category': 'Services/ERP Télécom',
    'author': 'ERP Télécom 2027',
    'license': 'Other proprietary',
    'depends': ['telecom_project', 'hr_timesheet'],
    'data': [
        'security/telecom_timesheet_security.xml',
        'security/ir.access.csv',
        'wizard/telecom_timesheet_reject_wizard_views.xml',
        'views/account_analytic_line_views.xml',
        'views/telecom_employee_cost_views.xml',
        'views/telecom_activity_views.xml',
        'views/project_project_views.xml',
        'views/res_company_views.xml',
        'report/telecom_timesheet_week_views.xml',
        'views/telecom_timesheet_menus.xml',
    ],
    'installable': True,
}
