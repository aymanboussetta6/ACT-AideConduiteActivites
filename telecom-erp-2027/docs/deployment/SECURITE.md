# Sécurité – ERP Télécom 2027

Référence : cahier des charges § 14 et règles absolues n° 5, 6, 9 et 11. Principe : **chaque utilisateur ne voit
que les données de ses agences et de son profil ; la direction générale voit tout.**

## Exigences et mise en œuvre

| Exigence (§ 14) | Mise en œuvre | Vérification |
|---|---|---|
| Authentification sécurisée | Mots de passe d'au moins 12 caractères (`auth_password_policy`, `PASSWORD_MIN_LENGTH`) ; blocage temporaire après 5 échecs (`LOGIN_COOLDOWN_AFTER`, 60 s) ; limitation Nginx à 20 tentatives de connexion par minute et par adresse ; double authentification (`auth_totp_mail`) disponible pour chacun, **obligatoire** quand `TOTP_POLICY` est renseigné (décision D23) | déploiement de recette : 6ᵉ échec → « trop d'erreurs », 12ᵉ requête rapide → 429 |
| Groupes | Profils technicien, responsable d'affaires, directeur des opérations, contrôle de gestion / finance, direction générale, administrateur fonctionnel (`telecom_core`) | `test_group_hierarchy`, `test_menus_by_profile` |
| Permissions par modèle | Chaque modèle spécifique a des droits par groupe dans `ir.access.csv` ; **aucun** n'est ouvert au portail ni au public | `test_every_model_has_access_rules`, `test_no_model_open_to_everyone` |
| Règles par agence et par affaire | Restrictions `ir.access` (agences autorisées de l'utilisateur et leurs agences filles) sur affaires, interventions, sites, commandes, production, pointages, achats, factures, documents, coûts | tests `test_telecom_agency`, `test_visibility_*`, recette de bout en bout (utilisateurs de Lyon) |
| Données financières | Montants, prix, coûts et marges invisibles pour le technicien ; coûts horaires, exports comptables, journaux réservés | `test_technician_sees_no_amounts`, `test_sensitive_models_are_reserved` |
| Journalisation | Journal d'audit `telecom.audit.log` (champs sensibles, changements d'état, suppressions), journal des échanges, historique des marges : **non modifiables et non supprimables, même par le superutilisateur** | `test_audit_log_is_append_only`, `test_log_cannot_be_*` |
| Historique des validations | Chaque transition d'état (production, pointage, affaire, facture, export) est journalisée avec l'utilisateur et la date | recette de bout en bout |
| Protection des documents | Documents rattachés aux affaires et à la production, visibles selon l'agence ; figés après validation ; pièces jointes servies uniquement à un utilisateur connecté | `test_telecom_document` |
| Gestion des sessions | Déconnexion après 12 h d'inactivité (`SESSION_MAX_INACTIVITY_HOURS`) ; cookie de session `Secure`, `HttpOnly`, `SameSite=Lax` | contrôle des en-têtes |
| Sauvegardes et restauration | `scripts/backup.sh` (base + pièces jointes + SHA-256), copie externe `BACKUP_REMOTE`, vérification mensuelle `restore.sh --verify` | voir `DEPLOYMENT.md` et `docs/recette/RECETTE.md` |
| Chiffrement des secrets | Secrets uniquement dans `.env` (droits 600, jamais dans Git) ; mot de passe maître stocké **haché** (PBKDF2-SHA512) dans la configuration Odoo ; HTTPS obligatoire (TLS 1.2/1.3) | contrôle de `config/odoo.conf` |

## Exposition réseau

* Serveur interne : accès par le réseau interne ou le VPN. Hébergement en ligne (D24, `HEBERGEMENT_EN_LIGNE.md`) :
  certificat Let's Encrypt (`CERT_MODE=letsencrypt`), double authentification obligatoire, restriction
  facultative par adresse (`ACCESS_ALLOW`), pare-feu 22 / 80 / 443.
* Seul Nginx est exposé (80 : validation du certificat et redirection, 443).
  Odoo n'écoute que sur `127.0.0.1` ; PostgreSQL n'est pas exposé.
* Gestionnaire de bases (`/web/database/*`) et service XML-RPC des bases (`/xmlrpc/db`) bloqués (403) ;
  `list_db = False`.
* En-têtes : HSTS, `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy` ; version de Nginx masquée.
* Accès API (`/xmlrpc/2/common`, `/json/2`) pour les applications internes : un utilisateur technique par
  application, avec une clé API et uniquement les droits nécessaires (jamais un compte administrateur).
* Sortie Internet : Odoo appelle quelques services Odoo (taux de pénalités de retard `l10n_fr_pdp_penalty_rate`,
  facture électronique si D4 la retient). Sans accès Internet ces appels échouent sans conséquence (avertissement
  dans le journal).

## Paramètres (fichier `.env`)

| Variable | Défaut | Effet |
|---|---|---|
| `PASSWORD_MIN_LENGTH` | 12 | longueur minimale des mots de passe |
| `SESSION_MAX_INACTIVITY_HOURS` | 12 | déconnexion après inactivité |
| `LOGIN_COOLDOWN_AFTER` / `LOGIN_COOLDOWN_DURATION` | 5 / 60 | blocage après N échecs, pendant N secondes |
| `TOTP_POLICY` | vide | `employee_required` : double authentification obligatoire pour les utilisateurs internes (le code est aussi envoyé par courriel à ceux qui ne l'ont pas activée) ; **suppose un serveur de courriel sortant configuré** |

Ils sont appliqués à chaque `scripts/deployment.sh` (`scripts/odoo_shell/security_settings.py`).

## Règles d'exploitation

* Un compte nominatif par personne ; pas de compte partagé ; désactiver (archiver) le compte au départ d'un
  collaborateur le jour même.
* Le compte administrateur (`ADMIN_LOGIN`) sert uniquement à l'administration ; double authentification activée.
* Revue des autorisations (profils et agences) chaque trimestre par la direction des opérations.
* Données de test : uniquement fictives ou anonymisées ; jamais de copie de la production sur un poste.
* La préproduction restaurée depuis la production contient des données réelles : mêmes règles d'accès que la
  production.
* Mises à jour de sécurité : image Odoo 20.0 et PostgreSQL 16 reconstruites chaque mois
  (`scripts/deployment.sh` après `docker compose pull`), d'abord en préproduction.

## Décisions à confirmer

* **D23** : rendre la double authentification obligatoire (recommandé pour tous les utilisateurs internes dès
  que le courriel sortant est configuré) ; durée d'inactivité avant déconnexion (12 h proposées : une journée de
  chantier).
