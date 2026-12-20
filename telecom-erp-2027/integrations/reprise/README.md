# Reprise de données (mise en service)

Modèles de fichiers de l'ERP pour la reprise des données de référence : clients et tiers, prestations, prix des
BPU, collaborateurs, coûts horaires chargés, sites.

* Modèles : `addons/telecom/telecom_exchange/data/reprise/*.csv` (lignes d'exemple **fictives**), joints aux
  connecteurs `REPRISE-*` dans Odoo (ERP Télécom › Configuration › Connecteurs).
* Procédure, ordre, contrôles et décision sur les affaires en cours : `docs/recette/REPRISE_DONNEES.md`.

Ces modèles ne décrivent **aucun** format FMAPP, COS, ACT ou comptable. Les fichiers remplis avec des données
réelles ne doivent jamais être déposés dans ce dépôt.
