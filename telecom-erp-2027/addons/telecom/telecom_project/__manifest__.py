{
    'name': 'ERP Télécom – Affaires, commandes, sites et interventions',
    'summary': 'Affaires numérotées NGT-AAAA-NNNN, budgets, commandes clients, sites, équipes et interventions',
    'description': """
Cœur opérationnel de l'ERP Télécom 2027, construit sur les modèles natifs d'Odoo (décision D1) :

* Affaire = projet Odoo marqué « affaire » : numéro NGT-AAAA-NNNN, agence, centre de coûts, client,
  opérateur, BPU, conducteur de travaux, cycle de vie (à lancer, en cours, suspendue, travaux terminés,
  clôturée, annulée) historisé.
* Budget de coûts par nature (initial figé au lancement, révisé historisé) et marge prévisionnelle.
* Commande client = commande de vente Odoo : confirmation impossible sans affaire du même client,
  numéro de commande client unique.
* Sites rattachés à une affaire ; équipes ; interventions = tâches de l'affaire avec site, technicien
  ou équipe responsable.
* Visibilité par agence des affaires, interventions et commandes.
""",
    'version': '20.0.1.0.0',
    'category': 'Services/ERP Télécom',
    'author': 'ERP Télécom 2027',
    'license': 'Other proprietary',
    'depends': ['telecom_agency', 'telecom_crm', 'project', 'sale_project', 'hr'],
    'data': [
        'security/telecom_project_security.xml',
        'security/ir.access.csv',
        'data/ir_sequence_data.xml',
        'views/project_project_views.xml',
        'views/telecom_project_site_views.xml',
        'views/telecom_team_views.xml',
        'views/project_task_views.xml',
        'views/sale_order_views.xml',
        'views/telecom_project_menus.xml',
    ],
    'installable': True,
}
