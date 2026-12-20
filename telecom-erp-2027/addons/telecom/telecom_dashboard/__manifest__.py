{
    'name': 'ERP Télécom – Tableaux de bord',
    'summary': 'Tableaux de bord direction générale, DAF, direction des opérations et responsables d’affaires',
    'description': """
Quatre tableaux de bord de l'ERP Télécom 2027, chacun réservé à son profil, construits sur les données déjà
calculées (photographies de marge, coûts consolidés, production, factures, pointage) : aucune donnée ressaisie,
la visibilité par agence s'applique.

* Direction générale : CA facturé par mois, production, rentabilité par agence et par affaire, alertes.
* DAF : factures clients et fournisseurs, retards, engagements, écarts budgétaires, coûts non affectés.
* Direction des opérations : affaires en cours, production par agence, rejets, heures, pointages à valider.
* Responsable d'affaires : ses affaires et leurs marges, sa production, ses pointages, ses achats.
""",
    'version': '20.0.1.0.0',
    'category': 'Services/ERP Télécom',
    'author': 'ERP Télécom 2027',
    'license': 'Other proprietary',
    'depends': ['telecom_cost_control'],
    'data': [
        'views/telecom_dashboard_views.xml',
        'views/telecom_dashboard_menus.xml',
    ],
    'installable': True,
}
