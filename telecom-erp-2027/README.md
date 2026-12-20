# ERP Télécom 2027

ERP / CRM d'une entreprise de travaux et d'infrastructures télécoms, construit sur **Odoo Community 20.0** et
**PostgreSQL 16**, hébergé sur un serveur interne. Objectif : piloter une activité de 5 M€ (puis 10 M€ et plus)
avec une rentabilité mesurable par affaire, par agence et par collaborateur.

## Contenu du dépôt

| Dossier | Contenu |
|---|---|
| `addons/telecom/` | Modules Odoo spécifiques (`telecom_core`, `telecom_agency`, `telecom_project`, `telecom_production`, `telecom_document`, `telecom_timesheet`, `telecom_purchase` et référentiel `telecom_crm` livrés ; les autres planifiés) |
| `docker/` | Image Odoo, `docker-compose.yml` (PostgreSQL, Odoo, Nginx HTTPS), surcouche développement |
| `config/` | Modèle de configuration Odoo (`odoo.conf.example`) |
| `scripts/` | `deployment.sh`, `backup.sh`, `restore.sh`, `run_tests.sh` |
| `integrations/` | Connecteurs FMAPP, COS, ACT, comptabilité (en attente des fichiers réels) |
| `tests/` | Modules de test et scénarios transverses |
| `docs/` | Architecture, schéma de données, règles de gestion, feuille de route, déploiement |
| `.github/workflows/` | Tests Odoo et contrôles de qualité à chaque push |

## Démarrage rapide

```bash
scripts/run_tests.sh        # tests dans des conteneurs jetables
scripts/deployment.sh       # installation d'une instance (voir docs/deployment/DEPLOYMENT.md)
```

## Documents de référence

* [Architecture](docs/architecture/ARCHITECTURE.md)
* [Schéma de données](docs/database/DATABASE_SCHEMA.md)
* [Règles de gestion](docs/business_rules/BUSINESS_RULES.md)
* [Feuille de route](docs/DEVELOPMENT_ROADMAP.md)
* [Déploiement, sauvegarde](docs/deployment/DEPLOYMENT.md)
* [Organisation réelle et points à confirmer](docs/organisation/ORGANISATION.md)
* [État du projet](PROJECT_STATUS.md)

## Règles de travail

* Branches : `main` (production), `develop` (intégration), `feature/*`, `fix/*`, `release/*` ; aucune fusion dans
  `main` sans tests verts et revue.
* Jamais de secret, de mot de passe ni de donnée personnelle dans Git (`.env` et `config/odoo.conf` sont ignorés).
* Jamais de modification du cœur Odoo ; jamais de format FMAPP / COS / ACT supposé.
