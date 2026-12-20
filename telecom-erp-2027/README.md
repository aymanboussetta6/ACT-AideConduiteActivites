# ERP Télécom 2027

ERP / CRM d'une entreprise de travaux et d'infrastructures télécoms, construit sur **Odoo Community 20.0** et
**PostgreSQL 16**, hébergé sur un serveur interne. Objectif : piloter une activité de 5 M€ (puis 10 M€ et plus)
avec une rentabilité mesurable par affaire, par agence et par collaborateur.

## Contenu du dépôt

| Dossier | Contenu |
|---|---|
| `addons/telecom/` | Modules Odoo spécifiques : les 12 modules sont livrés (`telecom_crm` : référentiel seulement, pipeline commercial en priorité 2 ; `telecom_exchange` : moteur livré, connecteurs en attente des fichiers réels) |
| `docker/` | Image Odoo, `docker-compose.yml` (PostgreSQL, Odoo, Nginx HTTPS), surcouche développement |
| `config/` | Modèle de configuration Odoo (`odoo.conf.example`) |
| `scripts/` | `deployment.sh`, `backup.sh`, `restore.sh`, `run_tests.sh`, `healthcheck.sh` (supervision), `perf/` (volumétrie fictive et mesures) |
| `integrations/` | Connecteurs FMAPP, COS, ACT, comptabilité (en attente des fichiers réels) ; modèles de reprise de données |
| `tests/` | Modules de test et scénarios transverses |
| `docs/` | Architecture, schéma de données, règles de gestion, feuille de route, déploiement, sécurité, recette, reprise, manuels utilisateurs |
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
* [Mise en ligne sur erp.pj-telecom.com](docs/deployment/HEBERGEMENT_EN_LIGNE.md)
* [Sécurité](docs/deployment/SECURITE.md) · [Supervision](docs/deployment/SUPERVISION.md) · [Mise en production](docs/deployment/MISE_EN_PRODUCTION.md)
* [Recette](docs/recette/RECETTE.md) · [Reprise des données](docs/recette/REPRISE_DONNEES.md)
* [Manuels utilisateurs](docs/user_manual/README.md)
* [Organisation réelle et points à confirmer](docs/organisation/ORGANISATION.md)
* [État du projet](PROJECT_STATUS.md)

## Règles de travail

* Branches : `main` (production), `develop` (intégration), `feature/*`, `fix/*`, `release/*` ; aucune fusion dans
  `main` sans tests verts et revue.
* Jamais de secret, de mot de passe ni de donnée personnelle dans Git (`.env` et `config/odoo.conf` sont ignorés).
* Jamais de modification du cœur Odoo ; jamais de format FMAPP / COS / ACT supposé.
