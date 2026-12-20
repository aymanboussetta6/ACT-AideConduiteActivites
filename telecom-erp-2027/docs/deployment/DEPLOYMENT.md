# Installation, mise à jour, sauvegarde

## Prérequis serveur (20 à 50 utilisateurs)

| Élément | Recommandé |
|---|---|
| Système | Ubuntu Server 24.04 LTS (ou Debian 12), à jour |
| Processeur / mémoire | 4 vCPU, 8 Go de RAM (16 Go au-delà de 30 utilisateurs simultanés) |
| Disque | 100 Go SSD (base + photos, DOE, plans) ; sauvegardes sur un autre support |
| Logiciels | Docker Engine avec le plugin Compose, `git`, `openssl`, `rsync` |
| Réseau | accès par le réseau interne ou le VPN ; ports 80/443 ouverts sur cette interface seulement |
| Électricité | onduleur |

## Environnements

Un dossier (clone du dépôt) et un fichier `.env` par environnement, sur le même serveur ou non :

| Environnement | `ENVIRONMENT` | `COMPOSE_PROJECT_NAME` | Remarques |
|---|---|---|---|
| Développement | `dev` | `telecom-erp-dev` | poste du développeur ; surcouche `docker/docker-compose.dev.yml` (modules montés en direct) |
| Tests | – | jetable | `scripts/run_tests.sh` crée et détruit sa propre base ; utilisé aussi par GitHub Actions |
| Préproduction | `preprod` | `telecom-erp-preprod` | copie de la production restaurée, pour la recette et la répétition des mises à jour ; ports différents (ex. 8443) |
| Production | `prod` | `telecom-erp-prod` | branche `main` uniquement, étiquetée (`release/*`) |

## Première installation

```bash
git clone <dépôt> telecom-erp-2027 && cd telecom-erp-2027
scripts/deployment.sh        # crée .env depuis .env.example puis s'arrête
nano .env                    # SERVER_NAME, COMPANY_NAME, ADMIN_LOGIN, ODOO_WORKERS, BACKUP_REMOTE…
scripts/deployment.sh        # génère les secrets, la configuration, le certificat, crée la base, installe, démarre
```

* Les secrets (`POSTGRES_PASSWORD`, `ODOO_MASTER_PASSWORD`, `ADMIN_PASSWORD`) sont générés dans `.env` (droits 600).
  Le mot de passe maître est écrit **haché** (PBKDF2-SHA512) dans `config/odoo.conf`.
* Paramètres de sécurité (`PASSWORD_MIN_LENGTH`, `SESSION_MAX_INACTIVITY_HOURS`, `LOGIN_COOLDOWN_*`,
  `TOTP_POLICY`) appliqués à chaque déploiement : voir `SECURITE.md`. Les modules `auth_totp_mail` et
  `auth_password_policy` font partie de `ODOO_MODULES`.
* Reprise des données de référence : `docs/recette/REPRISE_DONNEES.md` ; bascule : `MISE_EN_PRODUCTION.md`.
* Comptes nominatifs : copier `config/users.csv.example` en `config/users.csv` sur le serveur (nom, courriel,
  profil, agences) ; chaque déploiement crée les comptes absents et complète les autres (profil, agences), sans
  rien retirer. Ce fichier contient des données personnelles : il n'est **jamais** versionné. L'invitation est
  envoyée par courriel si le courriel sortant est configuré ; sinon l'administrateur définit le mot de passe
  (Paramètres › Utilisateurs). Profils : `technicien`, `responsable_affaires`, `directeur_operations`,
  `controle_gestion`, `direction`, `administrateur`.
* Le certificat auto-signé généré (`docker/nginx/certs/`) est à remplacer par un certificat de l'autorité
  interne de l'entreprise si elle existe (mêmes noms de fichiers : `server.crt`, `server.key`). Serveur
  accessible depuis Internet : `CERT_MODE=letsencrypt` (certificat obtenu et renouvelé par
  `scripts/certificate.sh`), voir `HEBERGEMENT_EN_LIGNE.md`.
* Première connexion : `https://<SERVER_NAME>`, compte `ADMIN_LOGIN` ; changer le mot de passe et activer la
  double authentification (Préférences > Sécurité du compte).
* `telecom_billing` installe la localisation française (`l10n_fr_account`) : le plan comptable français est
  chargé automatiquement pour une société française (vérifier le pays de la société dans `.env` / les paramètres).
  Comptes, journaux et taxes sont à valider avec l'expert-comptable avant la première facture (décision D20).
* Les connecteurs FMAPP, COS, ACT et logiciel comptable sont créés « en attente de fichiers réels » : ils ne
  peuvent rien importer tant que l'administrateur fonctionnel ne les a pas configurés et validés.

## Mise à jour (nouvelle version des modules)

```bash
git pull                       # ou git checkout <étiquette de version>
scripts/deployment.sh          # sauvegarde automatique, puis installation des modules manquants et mise à jour
```

Toujours répéter la mise à jour en préproduction (sur une copie restaurée de la production) avant la production.

## Sauvegarde et restauration

```bash
scripts/backup.sh                                     # base + pièces jointes + empreintes SHA-256, rétention BACKUP_RETENTION_DAYS
scripts/restore.sh --verify backups/<fichier>.dump    # restaure dans une base temporaire, contrôle, supprime
scripts/restore.sh backups/<fichier>.dump             # remplace la base (confirmation OUI, sauvegarde préalable)
```

Planification conseillée (`crontab -e` de l'utilisateur qui gère Docker) :

```
30 2 * * *  /opt/telecom-erp-2027/scripts/backup.sh >> /var/log/telecom-erp-backup.log 2>&1
0 6 1 * *   f=$(ls -t /opt/telecom-erp-2027/backups/*.dump | head -1) && /opt/telecom-erp-2027/scripts/restore.sh --verify "$f" >> /var/log/telecom-erp-backup.log 2>&1
```

Une sauvegarde qui reste sur le même disque ne protège de rien : renseigner `BACKUP_REMOTE` (NAS, autre site).

Durées mesurées sur une base fictive de 1 000 affaires (340 Mo) : sauvegarde 3 s (14 Mo), vérification de
restauration 11 s.

## Vérifications faites sur la version actuelle

Installation neuve, connexion HTTPS via Nginx, blocage du gestionnaire de bases, sauvegarde, vérification de
restauration, détection d'une sauvegarde corrompue, restauration complète, mise à jour avec sauvegarde
préalable : tous vérifiés le 19/12/2026 sur Odoo 20.0 / PostgreSQL 16 ; durcissement de sécurité, contrôle de
santé, sauvegarde et restauration d'une base de 1 000 affaires vérifiés le 20/12/2026 (voir `PROJECT_STATUS.md`
et `docs/recette/RECETTE.md`).

## Exploitation courante

```bash
cd telecom-erp-2027
docker compose --project-directory docker --env-file .env -f docker/docker-compose.yml ps        # état
docker compose --project-directory docker --env-file .env -f docker/docker-compose.yml logs -f odoo   # journaux
scripts/healthcheck.sh                                                                             # contrôle de santé
```

Supervision, journaux et tâches périodiques : `SUPERVISION.md`.
