# Journal des versions

## 0.3.0 – 19/12/2026 – Phase 3 : affaires, commandes, référentiel BPU

* Module `telecom_crm` 20.0.1.0.0 (partie référentielle) : opérateurs (contacts marqués, code unique),
  prestations avec article de vente « service » automatique, BPU versionnés (brouillon → actif → clos, prix figés
  une fois actifs, pas de chevauchement, nouvelle version qui clôt la précédente), prix des devis repris du BPU.
* Module `telecom_project` 20.0.1.0.0 : affaires sur les projets Odoo (numéro NGT-AAAA-NNNN par séquence annuelle
  modifiable, type client / interne, agence, centre de coûts, opérateur, BPU, conducteur de travaux, cycle de vie
  historisé), budget de coûts par nature (initial figé au lancement, révisions historisées), marge prévisionnelle
  avec ses limites, commandes clients contrôlées (affaire du même client obligatoire, n° de commande client
  unique), sites, équipes, interventions (technicien ou équipe obligatoire), visibilité par agence des projets,
  tâches, commandes et sites, données financières réservées.
* `telecom_core` 20.0.1.1.0 : options des mixins pour les modèles natifs (champ d'état renommé, verrouillage
  partiel, numérotation conditionnelle).
* `telecom_agency` 20.0.1.1.0 : agences visibles de chaque utilisateur (`telecom_visible_agency_ids`), cache des
  droits vidé aussi à la création ou suppression d'une agence.
* Configuration Odoo : option `log_db` invalide retirée du modèle `config/odoo.conf.example`.
* 35 nouveaux tests (87 au total).

## 0.2.0 – 19/12/2026 – Phase 2 : organisation

* Module `telecom_agency` 20.0.1.0.0 : directions et agences hiérarchisées, centres de coûts avec compte analytique
  automatique (plan « Centres de coûts »), agences autorisées et agence par défaut des utilisateurs, affectation et
  catégorie de personnel des employés, mixin `telecom.agency.mixin` (agence, centre de coûts, visibilité par agence).
* Visibilité par agence prouvée sur un document factice (`test_telecom_agency`) : lecture, création, déplacement,
  direction, direction générale, application immédiate des changements d'autorisation.
* `scripts/deployment.sh` s'arrête si un module demandé n'est pas installé.
* 26 nouveaux tests (52 au total).

## 0.1.0 – 19/12/2026 – Phase 1 : socle

* Arborescence du projet, documentation d'architecture, schéma de données, règles de gestion, feuille de route.
* Environnement Docker : Odoo Community 20.0, PostgreSQL 16, Nginx (HTTPS, gestionnaire de bases bloqué).
* Scripts : déploiement / mise à jour (sauvegarde préalable), sauvegarde avec empreintes et copie externe,
  restauration et vérification de restauration, tests en conteneurs jetables.
* Module `telecom_core` 20.0.1.0.0 : groupes et privilèges, journal d'audit inaltérable, mixins d'historisation,
  de workflow et de numérotation, référentiel des types d'activités ; 26 tests automatisés.
* Intégration continue GitHub Actions : tests Odoo, ruff, validation XML, shellcheck.
