# Journal des versions

## 0.1.0 – 19/12/2026 – Phase 1 : socle

* Arborescence du projet, documentation d'architecture, schéma de données, règles de gestion, feuille de route.
* Environnement Docker : Odoo Community 20.0, PostgreSQL 16, Nginx (HTTPS, gestionnaire de bases bloqué).
* Scripts : déploiement / mise à jour (sauvegarde préalable), sauvegarde avec empreintes et copie externe,
  restauration et vérification de restauration, tests en conteneurs jetables.
* Module `telecom_core` 20.0.1.0.0 : groupes et privilèges, journal d'audit inaltérable, mixins d'historisation,
  de workflow et de numérotation, référentiel des types d'activités ; 26 tests automatisés.
* Intégration continue GitHub Actions : tests Odoo, ruff, validation XML, shellcheck.
