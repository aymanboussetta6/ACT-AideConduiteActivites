{
    'name': 'ERP Télécom – Contrôle de gestion',
    'summary': 'Moteur de marge centralisé, coûts consolidés, alertes et historique des marges par affaire',
    'description': """
Contrôle de gestion de l'ERP Télécom 2027.

* Coûts consolidés (vue « Coûts par affaire ») : main-d'œuvre validée, commandes d'achat confirmées (engagé),
  factures fournisseurs validées (réel), par affaire, agence, centre de coûts et nature ; coûts non affectés.
* Moteur de marge unique (`telecom.margin.engine`) : chiffre d'affaires commandé, produit, accepté, facturé,
  encaissé ; budget initial et révisé ; coûts engagés et réels ; marge initiale, budgétée actualisée, sur
  production acceptée, réelle ; taux ; écart au budget ; reste à facturer. Toujours accompagné des limites du calcul.
* Alertes : dépassement de budget, marge négative, production non facturée, retard de facturation, semaines de
  pointage excessives, factures clients échues.
* Photographies de marge historisées (jamais recalculées), quotidiennes et à la demande.
""",
    'version': '20.0.1.0.0',
    'category': 'Services/ERP Télécom',
    'author': 'ERP Télécom 2027',
    'license': 'Other proprietary',
    'depends': ['telecom_billing', 'telecom_timesheet', 'telecom_purchase'],
    'data': [
        'security/ir.access.csv',
        'data/ir_cron_data.xml',
        'report/telecom_cost_entry_views.xml',
        'views/telecom_margin_snapshot_views.xml',
        'views/project_project_views.xml',
        'views/res_company_views.xml',
        'views/telecom_cost_control_menus.xml',
    ],
    'installable': True,
}
