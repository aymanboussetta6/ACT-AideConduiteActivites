# ERP Odoo auto-hébergé

Kit d'installation d'un **Odoo 19 Community** (gratuit, open source) sur votre propre serveur, avec HTTPS,
sauvegardes et une **API** pour que vos applications (ACT, site web, appli de pointage…) lisent et écrivent dans l'ERP.

```
Internet ──HTTPS──► Caddy (certificat automatique) ──► Odoo 19 ──► PostgreSQL 16
                                                       ▲
              vos applications : API JSON-2 + clé API ─┘
```

## Ce qui est installé

| Besoin | Application Odoo | Contenu |
|---|---|---|
| Vente | Ventes | Devis, commandes clients, envoi par e-mail, signature en ligne |
| Achat | Achats | Demandes de prix, commandes fournisseurs, réception des factures |
| Facturation | Facturation | Factures clients et fournisseurs, avoirs, paiements, TVA, plan comptable français |
| Pointage | Feuilles de temps + Projet | Saisie des heures par projet / tâche, coût horaire des employés, refacturation du temps passé |
| Notes de frais | Notes de frais | Dépenses des salariés, refacturation |
| Contrôle de gestion | Comptabilité analytique (activée) + **ACT** | Coûts et revenus par projet dans Odoo ; budget, valeur acquise, dérive et marge dans ACT, branché par l'API |

Ce qui relève de la version payante **Odoo Enterprise** et n'est donc pas inclus : l'application Comptabilité complète
(rapprochement bancaire avancé, états comptables), les budgets, la validation des feuilles de temps par les managers
et la saisie en grille. ACT couvre une partie de ces besoins (budgets, clôture mensuelle des
temps, contrôles). Pour la tenue comptable, voir avec l'expert-comptable : il peut travailler à partir des factures et
paiements d'Odoo.

**Facturation électronique** : la réforme française impose de recevoir les factures électroniques à partir de
septembre 2026 et, pour les PME, d'en émettre à partir de septembre 2027, via une plateforme agréée. Le module
d'échange Peppol d'Odoo est installé, mais le choix de la plateforme est à valider avec l'expert-comptable avant
la mise en production.

## Prérequis

- Un serveur Linux (Ubuntu 22.04 ou 24.04 LTS) : **2 vCPU, 4 Go de RAM, 40 Go de disque** au minimum pour une
  vingtaine d'utilisateurs. [Docker Engine](https://docs.docker.com/engine/install/ubuntu/) avec le plugin Compose.
- Un nom de domaine (ex. `erp.mondomaine.fr`) dont l'enregistrement DNS **A** pointe vers le serveur.
- Les ports **80 et 443** ouverts (le port 8069 reste fermé : Odoo n'est joignable que par Caddy).

## Installation

```bash
git clone <ce dépôt> && cd <dépôt>/erp-odoo
./installer.sh                # crée .env à partir de .env.exemple, puis s'arrête
nano .env                     # DOMAINE, NOM_SOCIETE, ADMIN_LOGIN (le reste peut rester tel quel)
./installer.sh                # génère les secrets, crée la base, installe les modules, démarre
```

À la fin : ouvrir `https://<DOMAINE>`, se connecter avec `ADMIN_LOGIN` et le mot de passe `ADMIN_MOT_DE_PASSE` de
`.env`, puis **changer ce mot de passe** et activer la double authentification (Préférences > Sécurité du compte).

`installer.sh` peut être relancé : une base existante est conservée, seuls les modules manquants sont installés.
Pour ajouter une application plus tard, l'ajouter à `MODULES` dans `.env` puis relancer `./installer.sh`.

Toujours passer par l'adresse `https://<DOMAINE>` : en accès direct sur le port 8069, la messagerie temps réel
d'Odoo est indisponible.

## Brancher vos applications (API)

### 1. Une clé par application

```bash
./creer_cle_api.sh api-act@mondomaine.fr "API ACT" 365
# UTILISATEUR_API=api-act@mondomaine.fr
# EXPIRATION=19/12/2027
# CLE_API=...   ← affichée une seule fois : la ranger dans les secrets de l'application
```

Le script crée un utilisateur technique dédié avec les droits Projet (création), Feuilles de temps (toutes) et
Employés. Un utilisateur par application : on peut ainsi couper l'accès d'une application (Configuration >
Utilisateurs > archiver, ou supprimer la clé) sans toucher aux autres. La clé expire au bout de la durée choisie.

### 2. Appeler l'API JSON-2

Chaque appel est un `POST https://<DOMAINE>/json/2/<modèle>/<méthode>` avec les paramètres en JSON :

```bash
# Lire les heures pointées depuis le 1er décembre
curl -s https://erp.mondomaine.fr/json/2/account.analytic.line/search_read \
  -H "Authorization: bearer $ODOO_CLE_API" -H "X-Odoo-Database: erp" -H "Content-Type: application/json" \
  -d '{"domain": [["date", ">=", "2026-12-01"], ["project_id", "!=", false]],
       "fields": ["date", "employee_id", "project_id", "task_id", "unit_amount", "amount", "name"]}'

# Pointer 2,5 h (employé 2, projet 5, tâche 12)
curl -s https://erp.mondomaine.fr/json/2/account.analytic.line/create \
  -H "Authorization: bearer $ODOO_CLE_API" -H "X-Odoo-Database: erp" -H "Content-Type: application/json" \
  -d '{"vals_list": [{"date": "2026-12-19", "employee_id": 2, "project_id": 5, "task_id": 12,
                      "unit_amount": 2.5, "name": "VT toiture"}]}'
```

`exemples/pointer_api.py` fait la même chose en Python, sans dépendance, en retrouvant l'employé par son nom et le
projet par son code site :

```bash
export ODOO_URL=https://erp.mondomaine.fr ODOO_BASE=erp ODOO_CLE_API=...
python3 exemples/pointer_api.py pointer --employe "Youssef" --projet 750012 --tache "Visite technique" --heures 2.5
python3 exemples/pointer_api.py lister --date 2026-12-19
```

Odoo calcule lui-même le coût de chaque ligne (heures × coût horaire renseigné sur la fiche de l'employé).
Documentation de l'API : <https://www.odoo.com/documentation/19.0/developer/reference/external_api.html>.
L'ancienne API XML-RPC fonctionne encore en Odoo 19, mais elle est dépréciée et sera retirée en Odoo 22 : utiliser
JSON-2 pour tout nouveau développement.

### 3. ACT (pilotage et contrôle de gestion)

Dans `config/odoo.yaml` d'ACT : `actif: true`, `url: https://<DOMAINE>`, `base: <NOM_BASE>` ; la clé dans la
variable `ODOO_CLE_API` ou `.streamlit/secrets.toml`. Convention : **un projet Odoo par site**, nommé
`<code site> - <nom>` (ACT peut créer les projets manquants). Vérification : `python scripts/tester_odoo.py`.

## Sauvegardes

```bash
./sauvegarder.sh                       # base + pièces jointes dans sauvegardes/, conservées 14 jours
crontab -e                             # chaque nuit à 2 h 30 :
30 2 * * * /chemin/erp-odoo/sauvegarder.sh >> /var/log/erp-sauvegarde.log 2>&1
./restaurer.sh sauvegardes/erp_AAAAMMJJ_HHMMSS.dump   # remplace la base (confirmation demandée)
```

**Copier `sauvegardes/` hors du serveur** (NAS, stockage objet, autre site), par exemple avec `rsync` ou `rclone`
dans la même tâche planifiée : une sauvegarde restée sur le serveur ne protège ni d'une panne de disque ni d'un
rançongiciel. Tester une restauration de temps en temps.

## Exploitation

| Action | Commande |
|---|---|
| État des services | `docker compose ps` |
| Journaux d'Odoo | `docker compose logs -f --tail 200 odoo` |
| Redémarrer | `docker compose restart odoo` |
| Correctifs de la version 19 | `./sauvegarder.sh && docker compose pull && ./installer.sh` |
| Module spécifique | voir `addons/README.md` |

Changer de version majeure (19 → 20) n'est pas une simple mise à jour : en Community, la migration de la base se fait
avec [OpenUpgrade](https://github.com/OCA/OpenUpgrade) et se prépare sur une copie. Rester sur la 19 tant qu'elle
est maintenue (trois versions majeures, soit jusqu'à fin 2028 environ).

## Sécurité

- `.env` (mots de passe, droits 600) et `odoo.conf` (mot de passe maître) ne sont **jamais** versionnés.
- Une seule base, invisible depuis le web (`list_db = False`) : le gestionnaire de bases d'Odoo est inaccessible.
- Seul Caddy est exposé (80/443) ; Odoo et PostgreSQL ne sont joignables que depuis le serveur. Pare-feu conseillé :
  `ufw allow OpenSSH && ufw allow 80,443/tcp && ufw enable`.
- Une clé API par application, avec une date d'expiration et des droits limités ; double authentification pour les
  administrateurs.

## Fichiers

```
docker-compose.yml    Services : PostgreSQL, Odoo, Caddy
Caddyfile             HTTPS et proxy (dont /websocket pour le temps réel)
.env.exemple          Paramètres à copier en .env
odoo.conf.modele      Modèle de configuration d'Odoo (odoo.conf est généré)
installer.sh          Installation / reprise
creer_cle_api.sh      Utilisateur technique + clé API pour une application
sauvegarder.sh        Sauvegarde base + pièces jointes, avec rotation
restaurer.sh          Restauration d'une sauvegarde
scripts/              Scripts exécutés dans Odoo (société, plan comptable, utilisateur API)
exemples/             Exemple d'appel de l'API (pointage)
addons/               Modules Odoo spécifiques (vide pour l'instant)
```
