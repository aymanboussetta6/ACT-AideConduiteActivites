{
    'name': 'ERP Télécom – Achats et sous-traitance',
    'summary': 'Achats et sous-traitance par affaire ou centre de coûts, nature de coût, coûts engagés',
    'description': """
Achats et sous-traitance de l'ERP Télécom 2027, sur les commandes d'achat natives d'Odoo.

* Commande d'achat rattachée à une affaire (ou, pour les frais généraux, à un centre de coûts) : confirmation
  refusée sans rattachement, ou sur une affaire clôturée / annulée ; affaire figée une fois la commande confirmée.
* Imputation analytique automatique : affaire et centre de coûts de l'affaire, ou centre de coûts choisi.
* Nature de coût (main-d'œuvre, sous-traitance, achats et matériel, engins, déplacements, autres), proposée selon
  le fournisseur (sous-traitant ou non), précisable par ligne : base de la comparaison au budget (phase 6).
* Sous-traitants identifiés sur les contacts ; visibilité par agence ; coûts engagés sur l'affaire.
""",
    'version': '20.0.1.0.0',
    'category': 'Services/ERP Télécom',
    'author': 'ERP Télécom 2027',
    'license': 'Other proprietary',
    'depends': ['telecom_project', 'purchase', 'project_purchase'],
    'data': [
        'security/telecom_purchase_security.xml',
        'security/ir.access.csv',
        'views/purchase_order_views.xml',
        'views/res_partner_views.xml',
        'views/project_project_views.xml',
        'views/telecom_purchase_menus.xml',
    ],
    'installable': True,
}
