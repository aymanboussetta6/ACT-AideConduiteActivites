{
    'name': 'ERP Télécom – Facturation et export comptable',
    'summary': 'Facturation de la production éligible, sans double facturation, et export vers la comptabilité',
    'description': """
Facturation de l'ERP Télécom 2027, sur les factures natives d'Odoo.

* Facture créée à partir des déclarations de production éligibles (acceptées par le client, commande confirmée) :
  une facture par commande client, une ligne par prestation, au prix figé de la production, rattachée à la ligne
  de commande (rapprochement avec la commande) ; facturation partielle déclaration par déclaration.
* Une ligne de production n'est facturée qu'une fois ; une prestation d'affaire ne se facture que depuis la
  production (hors acompte) ; une facture de production validée ne repasse pas en brouillon (correction par avoir).
* Facturé, encaissé, factures en retard et reste à facturer sur l'affaire.
* Export comptable par lots (factures, avoirs, et sur option factures fournisseurs et règlements) : une pièce
  n'est exportée qu'une fois, lot contrôlé par ses totaux, rejets de la comptabilité suivis et ré-exportables.
  Fichier au format FEC (format légal français) en attendant le format d'import du logiciel comptable.
""",
    'version': '20.0.1.0.0',
    'category': 'Services/ERP Télécom',
    'author': 'ERP Télécom 2027',
    'license': 'Other proprietary',
    'depends': ['telecom_production', 'l10n_fr_account'],
    'data': [
        'security/telecom_billing_security.xml',
        'security/ir.access.csv',
        'data/telecom_billing_data.xml',
        'wizard/telecom_billing_wizard_views.xml',
        'views/account_move_views.xml',
        'views/telecom_accounting_export_views.xml',
        'views/project_project_views.xml',
        'views/telecom_production_views.xml',
        'views/telecom_billing_menus.xml',
    ],
    'installable': True,
}
