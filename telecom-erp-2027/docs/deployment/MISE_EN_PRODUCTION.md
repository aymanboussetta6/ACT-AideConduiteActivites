# Mise en production – plan de bascule

Règle absolue n° 9 : rien n'est déployé en production sans avoir été testé, **en préproduction**, sur la version
exacte (étiquette Git) qui sera installée.

## 1. Prérequis (à réunir avant de fixer la date)

| # | Prérequis | Responsable | Statut |
|---|---|---|---|
| P1 | Serveur interne conforme (`DEPLOYMENT.md`), onduleur, accès VPN | informatique | à fournir |
| P2 | Nom DNS interne (`SERVER_NAME`) et certificat de l'autorité interne | informatique | à fournir |
| P3 | Cible des sauvegardes externes (`BACKUP_REMOTE` : NAS, autre site) | informatique | à fournir |
| P4 | Courriel sortant (serveur SMTP) pour les notifications et la double authentification | informatique | à fournir |
| P5 | Décisions D1, D2 (préfixe), D4 (facture électronique), D20 (format comptable), D22 (affaires en cours), D23 (sécurité) | direction | `PROJECT_STATUS.md` |
| P6 | Organisation réelle : agences, centres de coûts, utilisateurs et profils | direction des opérations | à saisir |
| P7 | Fichiers de reprise remplis (`docs/recette/REPRISE_DONNEES.md`) | chaque responsable de donnée | à préparer |
| P8 | Plan de comptes, journaux, taxes validés avec l'expert-comptable | DAF | à valider |
| P9 | Formation des utilisateurs clés (voir § 5) | chef de projet | à planifier |
| P10 | Connecteurs FMAPP, COS, ACT, comptabilité : **non bloquants** pour la mise en service (saisie manuelle et export FEC en attendant les fichiers réels) | – | – |

## 2. Répétition en préproduction (J-15 à J-5)

1. Installer la version candidate (étiquette `release/x.y.z`) sur le serveur, environnement `preprod`.
2. Dérouler toute la reprise de données (§ 3 à 9 de `REPRISE_DONNEES.md`) avec les **vrais fichiers**, mesurer
   la durée de chaque étape.
3. Recette par les utilisateurs clés : scénarios de `docs/recette/RECETTE.md` (une affaire réelle de bout en
   bout par agence et par métier), contrôle des droits avec un compte de chaque profil.
4. `scripts/healthcheck.sh` sans alerte, sauvegarde puis `restore.sh --verify`.
5. Corriger, publier une nouvelle étiquette, recommencer si nécessaire.
6. **Comité go / no-go** (J-3) : grille ci-dessous.

## 3. Grille go / no-go

| Critère | Go si |
|---|---|
| Tests automatisés (`scripts/run_tests.sh`) sur l'étiquette candidate | 0 échec |
| Recette utilisateurs | aucune anomalie bloquante ou majeure ouverte |
| Reprise de données répétée | contrôles de reprise signés ; durée compatible avec la fenêtre de bascule |
| Droits | chaque profil testé avec un compte réel |
| Sauvegarde / restauration | restauration vérifiée sur la préproduction ; copie externe en place |
| Supervision | `healthcheck.sh` planifié, alertes reçues par l'informatique |
| Formation | utilisateurs clés formés, supports distribués |
| Décisions | D22 (affaires en cours) et date de bascule validées par la direction |

## 4. Bascule (J)

Fenêtre conseillée : un vendredi après-midi ou un week-end ; date de bascule = **1er jour d'une période
comptable** (le mois) pour la facturation et le pointage.

| Heure | Étape |
|---|---|
| J-1 | Gel des outils actuels pour les données reprises (référentiels) ; dernière extraction des fichiers de reprise |
| H0 | `scripts/deployment.sh` sur la production (étiquette validée), base neuve ; `healthcheck.sh` |
| H0+1 h | Paramétrage : société, agences, centres de coûts, utilisateurs et profils, BPU (brouillon) |
| H0+2 h | Reprise des fichiers dans l'ordre ; contrôles de reprise ; activation des BPU |
| H0+4 h | Affaires reprises selon D22 ; sites |
| H0+5 h | Contrôles croisés par les responsables (nombres, sondages), **sauvegarde de référence** (`backup.sh`) conservée hors rotation |
| H0+6 h | Ouverture aux utilisateurs ; message de démarrage avec l'adresse et les contacts du support |

Production, pointage et facturation : à partir de la date de bascule, **uniquement** dans l'ERP. Aucune
production ne doit être facturée dans les deux systèmes (règle absolue n° 6) : la liste des productions déjà
facturées par l'ancien outil est arrêtée à la date de bascule.

## 5. Formation

| Public | Durée | Support |
|---|---|---|
| Techniciens et chefs d'équipe | 1 h 30 (sur smartphone) | `docs/user_manual/TECHNICIEN.md` |
| Responsables d'affaires | ½ journée | `docs/user_manual/RESPONSABLE_AFFAIRES.md` |
| Directeur des opérations | 2 h | `docs/user_manual/DIRECTION.md` + responsable d'affaires |
| Contrôle de gestion, comptabilité, DAF | ½ journée | `docs/user_manual/CONTROLE_GESTION.md` |
| Direction générale | 1 h | `docs/user_manual/DIRECTION.md` |
| Administrateur fonctionnel (1 à 2 personnes) | 1 journée | `docs/user_manual/ADMINISTRATEUR.md`, `REPRISE_DONNEES.md`, `SECURITE.md` |

Former d'abord les utilisateurs clés (un par agence et par profil) en préproduction ; ils relaient auprès de
leurs équipes et forment le premier niveau de support.

## 6. Après la bascule

* J à J+10 : support renforcé (utilisateurs clés + administrateur fonctionnel), point quotidien de 15 min,
  journal des anomalies (`PROJECT_STATUS.md`, section anomalies).
* J+1 : contrôle de la sauvegarde nocturne et de sa copie externe.
* Fin du premier mois : comparaison des marges de l'ERP avec le contrôle de gestion actuel, premier export
  comptable rapproché avec le logiciel comptable.

## 7. Retour arrière

Décidé par la direction si une anomalie bloquante ne peut pas être corrigée dans les 48 h :

1. Fermer l'accès (arrêt de Nginx : `docker compose … stop nginx`).
2. Sauvegarder la base dans son état (`backup.sh`), pour ne rien perdre de la saisie faite.
3. Reprendre les outils actuels, dégelés ; ressaisir dans ceux-ci les opérations faites dans l'ERP depuis la
   bascule (liste extraite de la sauvegarde).
4. Corriger, répéter en préproduction, nouvelle date de bascule.

Une mise à jour ratée (et non la bascule entière) se règle par `restore.sh` de la sauvegarde automatique faite
par `deployment.sh` avant chaque mise à jour, puis retour à l'étiquette précédente (`git checkout`).
