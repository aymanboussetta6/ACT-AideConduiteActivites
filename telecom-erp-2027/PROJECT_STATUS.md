# État du projet – ERP Télécom 2027

Mise à jour : 19/12/2026 · Phase en cours : **fin de la phase 1 (audit, architecture, socle)**

## Modules

| Module | Statut | Version | Tests |
|---|---|---|---|
| `telecom_core` | ✅ terminé | 20.0.1.0.0 | 15 tests du module + 11 tests des mixins (`test_telecom_core`) : 26/26 réussis |
| `telecom_agency` | ⏭ prochain (phase 2) | – | – |
| `telecom_crm`, `telecom_project` | à développer (phase 3) | – | – |
| `telecom_production`, `telecom_document` | à développer (phase 4) | – | – |
| `telecom_timesheet`, `telecom_purchase` | à développer (phase 5) | – | – |
| `telecom_billing`, `telecom_cost_control`, `telecom_dashboard` | à développer (phase 6) | – | – |
| `telecom_exchange` | à développer (phase 7) | – | bloqué : fichiers d'exemple réels |

## Environnement vérifié

| Élément | Résultat |
|---|---|
| Git, Docker 29.9, Docker Compose | disponibles |
| Odoo Community 20.0 | image officielle `odoo:20.0` (version 20.0 FINAL, Python 3.12) et branche `20.0` publiées |
| PostgreSQL | 16 (image officielle `postgres:16`) |
| Particularités Odoo 20 | droits unifiés `ir.access` (fin de `ir.model.access.csv`), privilèges de groupes, `models.Constraint` : pris en compte |
| Facture électronique | Odoo 20 Community contient `l10n_fr_pdp` (« France – E-Invoicing (Approved Platform) ») : voir décision D4 |

## Tests réussis

| Test | Résultat |
|---|---|
| `scripts/run_tests.sh` (installation de `telecom_core` + `test_telecom_core` sur base neuve) : 26 tests du projet ; Odoo en compte 28 avec 2 suites JavaScript du module `web` | ✅ 0 échec, 0 erreur |
| Lint : ruff (Python), XML bien formé, shellcheck (scripts) | ✅ |
| Déploiement complet `scripts/deployment.sh` (base neuve, langue française, société, modules) | ✅ |
| Interface via Nginx en HTTPS : connexion, écrans « Types d'activités » et « Journal d'audit », sans erreur JavaScript | ✅ |
| Gestionnaire de bases inaccessible (`/web/database/*` → 403), HTTP redirigé vers HTTPS | ✅ |
| Sauvegarde (base + pièces jointes + SHA-256) | ✅ |
| Vérification de restauration dans une base temporaire | ✅ |
| Détection d'une sauvegarde corrompue (empreinte invalide) | ✅ |
| Restauration complète puis redémarrage | ✅ |
| Mise à jour d'une instance existante (sauvegarde préalable, `-u` des modules telecom) | ✅ |

## Tests échoués

Aucun. (Le premier passage a révélé une erreur dans un test, pas dans le module : un menu racine sans
sous-menu accessible est masqué par Odoo ; test corrigé.)

## Non vérifié dans cet environnement

* Workflows GitHub Actions : écrits, ils s'exécuteront au premier push sur le dépôt `telecom-erp-2027`.
* Copie externe des sauvegardes (`BACKUP_REMOTE`, rsync) : dépend de la cible de l'entreprise.
* Redirection HTTP → HTTPS sur un port non standard (l'URL perd le port) : sans effet en production (443).

## Décisions attendues

| # | Sujet | Proposition |
|---|---|---|
| D1 | Correspondance des modèles avec les objets natifs (affaire = `project.project` étendu, intervention = `project.task`, commande = `sale.order`, pointage = `account.analytic.line` étendue) | adopter (détail : `docs/architecture/ARCHITECTURE.md` § 5) |
| D2 | Signification et paramétrage du préfixe « NGT » des références d'affaires | préciser : trigramme de la société ? un préfixe par agence ? |
| D3 | Emplacement du code : le socle est provisoirement dans le dossier `telecom-erp-2027/` du dépôt ACT | créer le dépôt `telecom-erp-2027` et y transférer l'historique |
| D4 | Facture électronique (émission obligatoire pour les PME en septembre 2027) : si Odoo émet les factures, elles doivent passer par une plateforme agréée | soit `l10n_fr_pdp` d'Odoo (conditions commerciales à vérifier), soit émission par le logiciel comptable actuel à partir de l'export Odoo ; à trancher avec l'expert-comptable avant la phase 6 |
| D5 | Licence des modules spécifiques | « Tous droits réservés », usage interne (fichier `LICENSE`) |
| D6 | Kit Odoo 19 réalisé précédemment (branche `claude/pointage-controle-gestion-skue3l`, dossier `erp-odoo/`) | remplacé par ce socle Odoo 20 ; le connecteur ACT ↔ Odoo de cette branche sera repris en phase 7 |

## Points bloquants

* Aucun pour la phase 2, hormis la liste des agences et centres de coûts (une liste fictive suffit pour démarrer).
* Phase 7 : fichiers d'échange réels anonymisés FMAPP, COS, ACT, logiciel comptable.
* Mise en production : caractéristiques du serveur interne, nom DNS interne, solution VPN, cible des sauvegardes.

## Prochaines étapes

1. Valider les décisions D1 à D6.
2. Phase 2 : `telecom_agency` (agences, centres de coûts, plan analytique, visibilité par agence, profils).
3. Constituer le dossier de fichiers réels anonymisés (BPU, commandes, exports FMAPP / COS / ACT, facture, export comptable, pointage).
