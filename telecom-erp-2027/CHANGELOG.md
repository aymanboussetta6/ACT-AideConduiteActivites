# Journal des versions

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
