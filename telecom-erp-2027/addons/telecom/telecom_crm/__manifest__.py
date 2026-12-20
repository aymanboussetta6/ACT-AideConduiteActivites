{
    'name': 'ERP Télécom – Référentiel commercial (prestations, opérateurs, BPU)',
    'summary': 'Catalogue des prestations, opérateurs, bordereaux de prix unitaires (BPU) versionnés',
    'description': """
Partie référentielle du module CRM de l'ERP Télécom 2027 (le pipeline commercial viendra ensuite, priorité 2).

* Opérateurs (Orange, Free, SFR, Bouygues… à saisir) : marqueur sur les contacts.
* Prestations : catalogue interne, chacune liée à un article de vente « service » créé automatiquement.
* BPU : bordereau de prix unitaires par client (et opérateur / contrat), versionné, daté ; un BPU actif
  est figé (ses prix ne changent plus : on crée une nouvelle version).
* Devis et commandes : BPU proposé selon le client et la date, prix unitaires repris du BPU.

Les formats des BPU opérateurs ne sont pas encore connus : aucun import n'est fourni (règle 10).
""",
    'version': '20.0.1.0.1',
    'category': 'Services/ERP Télécom',
    'author': 'ERP Télécom 2027',
    'license': 'Other proprietary',
    'depends': ['telecom_core', 'sale_management', 'uom'],
    'data': [
        'security/ir.access.csv',
        'views/telecom_service_views.xml',
        'views/telecom_price_list_views.xml',
        'views/res_partner_views.xml',
        'views/sale_order_views.xml',
        'views/telecom_crm_menus.xml',
    ],
    'installable': True,
}
