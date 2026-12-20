# État du projet – ERP Télécom 2027

Mise à jour : 20/12/2026 · Phase en cours : **phase 8 – recette technique terminée ; mise en production en attente du serveur, des fichiers de reprise réels et des décisions D22 / D23**

## Modules

| Module | Statut | Version | Tests |
|---|---|---|---|
| `telecom_core` | ✅ terminé | 20.0.1.1.0 | 15 tests du module + 12 tests des mixins (`test_telecom_core`) : 27/27 réussis |
| `telecom_agency` | ✅ terminé | 20.0.1.2.0 | 18 tests du module + 9 tests de visibilité (`test_telecom_agency`) : 27/27 réussis |
| `telecom_crm` | ✅ partie référentielle (opérateurs, prestations, BPU) ; pipeline commercial à venir | 20.0.1.0.1 | 12/12 réussis |
| `telecom_project` | ✅ terminé | 20.0.1.1.0 | 23/23 réussis (dont scénario financier, visibilité par agence, centre de coûts analytique) |
| `telecom_production` | ✅ terminé (exports FMAPP / COS en phase 7) | 20.0.1.0.1 | 14/14 réussis (circuit complet, droits, prix figés, rejets, scénario 80 000 € acceptés) |
| `telecom_document` | ✅ terminé | 20.0.1.0.0 | 6/6 réussis (versions, justificatifs requis, gel après validation, droits) |
| `telecom_timesheet` | ✅ terminé (D1 appliquée par défaut, à confirmer) | 20.0.1.0.0 | 9/9 réussis (durée, coût figé par période, circuit, refus, propres heures, correction, cumuls et centre de coûts, droits, heures sup.) |
| `telecom_purchase` | ✅ terminé | 20.0.1.0.0 | 4/4 réussis (imputation, règles de confirmation, engagé 40 000 € dont 30 000 € de sous-traitance, droits) |
| `telecom_billing` | ✅ terminé (export au format FEC en attendant le format du logiciel comptable, D20 ; D4 à trancher) | 20.0.1.0.0 | 7/7 réussis (facturation de la production facturable, anti-double facturation, ligne hors production refusée, avoir, droits ; export, rapprochement, pas de double export, rejet et annulation) |
| `telecom_cost_control` | ✅ terminé (D19 à confirmer) | 20.0.1.0.0 | 6/6 réussis (**scénario NGT-2027-0001 complet**, coûts réels et non affectés, alertes, limite « aucun coût », historique des marges, droits) |
| `telecom_dashboard` | ✅ terminé | 20.0.1.0.0 | 2/2 réussis (menus et données par profil, menus réservés masqués) |
| `telecom_exchange` | ✅ moteur terminé ; connecteurs de reprise livrés ; connecteurs FMAPP / COS / ACT / comptabilité **en attente de fichiers réels** | 20.0.1.1.0 | 8/8 réussis sur un connecteur fictif (détection des formats, erreurs puis import, doublons, mise à jour, règles du modèle cible, filtre de recherche, tout ou rien, XML durci, droits et export) |
| `test_telecom_acceptance` (recette, jamais installé en production) | ✅ | – | 8/8 réussis : chaîne de bout en bout (critères 1 à 13), audit des droits (5 tests), reprise des données (2 tests) |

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
| `scripts/run_tests.sh` (installation des 12 modules et de leurs modules de test sur base neuve) : 144 tests du projet ; Odoo en compte 146 avec 2 suites JavaScript du module `web` | ✅ 0 échec, 0 erreur, aucune ligne ERROR dans le journal |
| Lint : ruff (Python), XML bien formé, shellcheck (scripts) | ✅ |
| Déploiement complet `scripts/deployment.sh` (base neuve, langue française, société, modules) | ✅ |
| Interface via Nginx en HTTPS : connexion, écrans « Types d'activités » et « Journal d'audit », sans erreur JavaScript | ✅ |
| Gestionnaire de bases inaccessible (`/web/database/*` → 403), HTTP redirigé vers HTTPS | ✅ |
| Sauvegarde (base + pièces jointes + SHA-256) | ✅ |
| Vérification de restauration dans une base temporaire | ✅ |
| Détection d'une sauvegarde corrompue (empreinte invalide) | ✅ |
| Restauration complète puis redémarrage | ✅ |
| Mise à jour d'une instance existante (sauvegarde préalable, `-u` des modules telecom) | ✅ |
| Phase 2 : installation de `telecom_agency` sur une instance de la phase 1 (mise à jour réelle) | ✅ |
| Phase 2 : arrêt du déploiement si un module demandé est inconnu | ✅ |
| Phase 2, navigateur : création d'une direction, d'une agence et d'un centre de coûts (compte analytique créé), autorisations d'un utilisateur (onglet « ERP Télécom »), affectation d'un employé (agence et centre proposés automatiquement), refus d'un code en double ; aucune erreur JavaScript | ✅ |
| Phase 3 : mise à jour réelle d'une instance de la phase 2 contenant des données (sauvegarde, installation de `telecom_crm` et `telecom_project`, montée de version du socle et des agences) | ✅ |
| Phase 4 : mise à jour réelle d'une instance de la phase 3 contenant une affaire lancée et une commande confirmée (sauvegarde, installation de `telecom_production` et `telecom_document`, montée de version des agences) | ✅ |
| Phase 4, navigateur : déclaration créée à l'écran (numéro PROD-2026-…, site, équipe et technicien repris de l'intervention, prix du BPU), photo déposée dans l'onglet « Justificatifs », circuit complet jusqu'à l'acceptation client par l'assistant (justificatifs figés ensuite), boutons « Production » et « Documents » et cumuls de production sur l'affaire, listes documents / types / rejets / motifs, menus ; aucune erreur JavaScript | ✅ |
| Phase 5 : mise à jour réelle d'une instance de la phase 4 contenant une affaire lancée (sauvegarde, installation de `telecom_timesheet` et `telecom_purchase`, montée de version de `telecom_project` avec migration : centre de coûts analytique reporté sur l'affaire existante) | ✅ |
| Phase 5, navigateur : coût horaire chargé saisi, heures saisies dans la liste (8 h calculées, site repris de l'intervention), soumises et validées par les boutons de la liste, commande à un sous-traitant sur l'affaire (nature « Sous-traitance », centre de coûts repris, confirmée), cumuls sur l'affaire (8 h, main-d'œuvre 256 €, engagé 3 000 € dont sous-traitance 3 000 €), rapport hebdomadaire (35 h de référence), menus « Pointage » et « Achats » ; aucune erreur JavaScript | ✅ |
| Phases 6 et 7 : déploiement complet des 12 modules sur base neuve (plan comptable français chargé automatiquement) | ✅ |
| Phases 6 et 7, navigateur : « Facturer la production » depuis l'affaire (2 productions, 7 500 € HT), facture créée puis comptabilisée (9 000 € TTC), remise en brouillon refusée (« Corriger par un avoir »), lot d'export EXPC-2026-0001 (1 pièce, débit = crédit = 9 000 €, fichier FEC, rapprochement en attente), indicateurs du contrôle de gestion sur l'affaire, tableaux de bord DG / DAF / opérations / responsable d'affaires, historique des marges, 4 connecteurs « en attente de fichiers réels » ; aucune erreur JavaScript | ✅ |
| Phase 3, navigateur : création d'une affaire (numéro NGT-2026-0001, centre de coûts et BPU proposés automatiquement), budget initial, lancement (budget initial figé), listes affaires / BPU / sites / interventions / commandes / équipes, menus ; aucune erreur JavaScript | ✅ |

## Tests échoués

Aucun à ce jour. Problèmes trouvés par les tests et corrigés pendant le développement :

* phase 1 : test erroné sur la visibilité d'un menu racine vide (le module était correct) ;
* phase 2 : **un utilisateur pouvait déplacer un document vers une agence non autorisée** (Odoo 20 contrôle les
  droits d'écriture avant la modification) : contrôle ajouté après écriture dans le mixin ;
* phase 2 : **un changement d'autorisation ne s'appliquait qu'après redémarrage** (domaines de droits mis en cache
  par utilisateur) : invalidation du cache ajoutée ;
* phase 2 : refus de supprimer un centre de coûts déjà imputé en analytique (la vérification ne voyait pas les
  imputations du plan « Centres de coûts ») : corrigé ;
* phase 2 : `deployment.sh` continuait si un module demandé était introuvable : il s'arrête désormais.
* phase 3 : **la direction générale ne voyait pas une agence créée pendant la session** (agences visibles gardées en
  cache) : invalidation ajoutée ;
* phase 3 : une affaire « à lancer » avec client ne pouvait pas être supprimée (accès portail créé automatiquement
  par Odoo) ; les affaires sont désormais internes par défaut (pas d'accès portail automatique du client) ;
* phase 3, écran : le client d'une nouvelle affaire était masqué (affaire non « facturable » par défaut) et le
  budget révisé restait à 0 lors d'une saisie à l'écran : corrigés ;
* avertissement de configuration Odoo (`log_db`) supprimé du modèle de configuration.
* phase 4 : **un responsable d'affaires ne pouvait pas choisir les techniciens** (Odoo 20 réserve la lecture des
  employés aux utilisateurs RH) : lecture des employés de ses agences ajoutée ;
* phase 4 : après un rejet, la quantité validée précédente empêchait de corriger à la baisse la quantité déclarée :
  les quantités validées repartent de zéro à chaque reprise en correction (anciennes valeurs dans le journal) ;
* phase 4, écran : le site et l'équipe de l'intervention n'étaient pas repris à la création depuis le formulaire
  (valeurs vides envoyées explicitement) : corrigé, et remplissage immédiat au choix de l'intervention ;
* phase 4 : Odoo 20 refuse les octets bruts dans un champ binaire (base64 ou `BinaryValue` attendus) : pris en
  compte dans les tests.
* phase 5 : Odoo ne recalcule le coût d'une ligne de temps que si les heures, l'employé ou le compte changent ;
  un changement de date le recalcule désormais (coût de la période de la nouvelle date) ;
* phase 5 : le champ des taxes des lignes d'achat s'appelle `tax_ids` en Odoo 20 (et non plus `taxes_id`) ;
* phase 5, écran : l'affaire d'une commande fournisseur était dans l'onglet « Autres informations » : remontée
  sous le fournisseur avec le centre de coûts, l'agence et la nature de coût ; bouton « Achats » en doublon du
  bouton natif « Bons de commande fournisseur » retiré ; libellé des limites de la marge corrigé.
* phase 6 : une facture créée depuis une affaire sans société renseignée n'avait ni devise ni société : elles sont
  reprises de la commande client ;
* phase 6 : **les coûts consolidés et les marges valaient 0 juste après une saisie** (vues SQL lues avant
  l'écriture en base des données en attente) : le moteur force l'écriture avant lecture ;
* phase 6 : réexporter une pièce rejetée heurtait l'index « une pièce dans un seul lot » (rejet pas encore écrit) :
  corrigé ;
* phase 6, écran : **une affaire produite et facturée sans aucun coût saisi affichait 100 % de marge sans
  avertissement** (règle absolue 7) : limite « aucun coût enregistré » ajoutée ;
* phase 7 : un utilisateur du contrôle de gestion ne pouvait pas importer ni exporter (lecture de la définition
  des champs réservée à l'administrateur) : lue en superutilisateur, les données restent soumises aux droits de
  l'utilisateur ;
* phase 7 : **deux lignes ne différant que par la casse (« pm-01 » / « PM-01 ») n'étaient pas vues comme doublons** :
  la clé externe applique la transformation de la colonne ;
* phase 7 : la simulation de l'import écrivait les violations de contrainte attendues dans le journal du serveur :
  rendues silencieuses ;
* phase 6 : le test de la phase 3 supposait des sources de marge manquantes : il s'adapte aux modules installés.
* phase 8 (recette) : **une nouvelle version de BPU prenait le nom « … (copy) »** : corrigé ;
* phase 8 (sécurité) : **`/xmlrpc/2/db` répondait par une trace Python**, **cookie de session sans `Secure` ni
  `SameSite`**, **mot de passe maître en clair** dans la configuration, pas de limitation des tentatives de
  connexion, sessions de 7 jours : corrigés ;
* phase 8 : le filtre de recherche d'un lien d'import n'était pas contrôlé à l'enregistrement : corrigé ;
* phase 8 (reprise) : Odoo 20 déduit « société » du n° de TVA (colonne de modèle inopérante, retirée) ; le module
  d'échange pouvait s'installer avant le pointage et les achats (connecteur des coûts horaires absent) :
  dépendances corrigées ; Odoo 20 n'accepte plus `datas` à la création d'une pièce jointe (`raw`) ;
* phase 8 : le garde-fou « jamais en production » du générateur de volumétrie ne recevait pas `ENVIRONMENT` :
  variable transmise au conteneur Odoo.

| Phase 8 : `scripts/run_tests.sh` complet (12 modules + modules de test + recette) : 153 tests du projet (155 avec les 2 suites web d’Odoo) | ✅ 0 échec, 0 erreur, aucune ligne ERROR |
| Phase 8 : recette des 14 critères d'acceptation, sécurité, performance, sauvegarde : détail dans `docs/recette/RECETTE.md` | ✅ |
| Phase 8 : déploiement durci (paramètres de sécurité appliqués, mot de passe maître haché, cookie `Secure; HttpOnly; SameSite=Lax`, `/xmlrpc/2/db` → 403, limitation Nginx → 429, blocage après 5 échecs) | ✅ |
| Phase 8 : volumétrie fictive de 1 000 affaires (20 000 déclarations, 84 000 lignes de temps, base de 340 Mo) : 11 mesures dans les cibles (liste des affaires 1,2 s, moteur de marge sur tout le parc 37 s) | ✅ |
| Phase 8 : sauvegarde de cette base en 3 s, vérification de restauration en 11 s | ✅ |
| Phase 8 : mise à jour réelle d'une instance de la phase 7 (sauvegarde, modules de sécurité, connecteurs de reprise créés par la migration, contrôle de santé) | ✅ |
| Mise en ligne (D24) : restriction par adresse (refus → 403, autorisé → 200, valeur invalide refusée au déploiement), validation Let's Encrypt servie en HTTP pendant la restriction, redirection HTTP → HTTPS, copie du certificat et rechargement de Nginx. **Non vérifié ici** : émission réelle par Let's Encrypt (autorité injoignable depuis l'environnement de développement) | ✅ (partiel) |
| Comptes nominatifs depuis `config/users.csv` (non versionné) : 4 comptes créés au premier déploiement, complétés sans doublon au second ; profils administrateur et direction générale vérifiés ; sans courriel sortant, l'invitation échoue proprement | ✅ |
| Phase 8 : `scripts/healthcheck.sh` (11 contrôles OK ; Nginx arrêté → critique, code 2) ; rotation des journaux | ✅ |

## Non vérifié dans cet environnement

* Workflows GitHub Actions : écrits, ils s'exécuteront au premier push sur le dépôt `telecom-erp-2027`.
* Copie externe des sauvegardes (`BACKUP_REMOTE`, rsync) : dépend de la cible de l'entreprise.
* Redirection HTTP → HTTPS sur un port non standard (l'URL perd le port) : sans effet en production (443).
* Double authentification obligatoire (`TOTP_POLICY`) : demande un serveur de courriel sortant (D23).
* Recette utilisateurs, ergonomie smartphone sur le terrain, reprise sur fichiers réels : en préproduction.
* Sans accès Internet, Odoo journalise un avertissement à la comptabilisation des factures (taux de pénalités de
  retard via `pdp.api.odoo.com`) : sans conséquence.

## Décisions attendues

| # | Sujet | Proposition |
|---|---|---|
| D1 | Correspondance des modèles avec les objets natifs (affaire = `project.project` étendu, intervention = `project.task`, commande = `sale.order`, pointage = `account.analytic.line` étendue, achats = `purchase.order`) | **appliquée par défaut** (phase 3 : affaires, interventions, commandes ; phase 5 : pointage et achats) ; **à confirmer**. Détail : `docs/architecture/ARCHITECTURE.md` § 5 |
| D2 | Préfixe des références d'affaires | en place : `NGT-AAAA-NNNN`, modifiable dans la séquence « Affaires ERP Télécom ». **« NGT » correspond au sous-traitant Next Generation Telecom** : quel préfixe pour les affaires de PJ Telecom (ex. `PJT-2027-0001`) ? |
| D3 | Emplacement du code : le socle est provisoirement dans le dossier `telecom-erp-2027/` du dépôt ACT | créer le dépôt `telecom-erp-2027` et y transférer l'historique |
| D4 | Facture électronique (émission obligatoire pour les PME en septembre 2027) : si Odoo émet les factures, elles doivent passer par une plateforme agréée | soit `l10n_fr_pdp` d'Odoo (conditions commerciales à vérifier), soit émission par le logiciel comptable actuel à partir de l'export Odoo ; à trancher avec l'expert-comptable avant la phase 6 |
| D5 | Licence des modules spécifiques | « Tous droits réservés », usage interne (fichier `LICENSE`) |
| D7 | Organisation réelle | **reçue le 19/12/2026** : PJ Telecom, agences Rosny-sous-Bois et Villepinte, sous-traitants (Next Generation Telecom…), Intercom Consulting (Tunis), 5 métiers. Correspondance et points à confirmer : `docs/organisation/ORGANISATION.md` |
| D8 | Affaires sans commande : faut-il autoriser le lancement d'une affaire client sans commande confirmée ? | autorisé aujourd'hui (la marge affiche alors ses limites) |
| D9 | Accès des clients au portail (suivi de leurs affaires) | désactivé par défaut ; activable affaire par affaire (visibilité du projet) |
| D10 | Métiers (mobile, fibre, bornes électriques, vidéosurveillance, sécurité incendie) | recommandé : champ « Métier » obligatoire sur l'affaire + plan analytique « Métiers » (développement) ; alternative : centres de coûts agence × métier |
| D11 | Intercom Consulting (Tunis), centre de coûts et sous-traitant | recommandé : entité de type agence « Intercom Consulting – Tunis » avec son centre de coûts ; dépend de son rôle et de son accès à l'ERP (RGPD hors UE) |
| D13 | Justificatifs exigés pour valider une déclaration (ex. photos avant / après pour la fibre, compte rendu pour la vidéosurveillance) | aucun type requis par défaut ; à choisir par métier dans « Configuration › Types de documents » (case « requis », types d'activité concernés) |
| D14 | Acceptation client : qui transmet et qui saisit l'acceptation ou le rejet (responsable d'affaires seul aujourd'hui) ; délai de relance d'une production transmise sans réponse | à préciser avec les exemples de déclarations |
| D12 | Contrats de maintenance (sécurité incendie, vidéosurveillance, bornes) | à préciser : existent-ils ? non prévus au cahier des charges |
| D15 | Heures supplémentaires : référence hebdomadaire, calcul par jour, majorations (25 % / 50 %), contingent annuel, temps de déplacement, travail de nuit et du dimanche | en place : heures au-delà de 35 h par semaine (référence modifiable par société) ; le reste attend les règles RH (convention collective, accords) |
| D16 | Coûts horaires chargés : qui les fournit et les saisit (paie, expert-comptable, contrôle de gestion), à quel rythme ; coût des sous-traitants en régie | saisie réservée au contrôle de gestion et à la direction ; une ligne sans coût est signalée |
| D17 | Sous-traitants : suivi des attestations de vigilance (URSSAF, tous les 6 mois) et des contrats de sous-traitance | **non développé** (hors cahier des charges) ; proposition : type de document « attestation de vigilance » avec date d'échéance et alerte, commande bloquée si l'attestation a expiré |
| D18 | Avoir sur une facture de production : faut-il rendre la production de nouveau facturable ? | **non par défaut** : l'avoir annule le montant, la production reste « facturée » ; une refacturation passe par une nouvelle déclaration. À confirmer |
| D19 | « Marge prévisionnelle sur coût réel » du cahier des charges | calculée aujourd'hui comme production acceptée − coûts engagés (20 000 € dans le scénario) ; une marge à terminaison (projection sur le reste à produire) demande une règle à valider |
| D20 | Format de l'export comptable | **FEC** (format légal français, 18 colonnes) par défaut ; à remplacer ou compléter par le format d'import du logiciel comptable actuel dès réception d'un fichier exemple ; comptes, journaux et axes analytiques à valider avec l'expert-comptable |
| D21 | Seuils des alertes | retard de facturation : 30 jours après acceptation ; pointages excessifs : plus de 48 h par semaine (maximum légal) ; modifiables par société dans « Contrôle de gestion » |
| D22 | Affaires en cours à la date de bascule | **recommandé : démarrage à zéro** (nouvelles affaires dans l'ERP, affaires en cours terminées dans les outils actuels) ; alternatives : reprise du reste à faire, reprise complète (déconseillée). Détail : `docs/recette/REPRISE_DONNEES.md` |
| D23 | Sécurité : double authentification obligatoire, durée d'inactivité avant déconnexion | proposé : obligatoire pour tous les utilisateurs internes dès que le courriel sortant est configuré ; 12 h d'inactivité (une journée de chantier) |
| D24 | Hébergement : mise en ligne sur `erp.pj-telecom.com` (demandée le 20/12/2026) au lieu du serveur interne + VPN figé au cahier des charges | **demandée par la direction** ; préparée : certificat Let's Encrypt automatique (`CERT_MODE`), restriction facultative par adresse (`ACCESS_ALLOW`), guide `docs/deployment/HEBERGEMENT_EN_LIGNE.md` ; à faire : serveur (France / UE), DNS, courriel sortant, double authentification obligatoire (D23) |
| D6 | Kit Odoo 19 réalisé précédemment (branche `claude/pointage-controle-gestion-skue3l`, dossier `erp-odoo/`) | remplacé par ce socle Odoo 20 ; le connecteur ACT ↔ Odoo de cette branche sera repris en phase 7 |

## Points bloquants

* Pointage : règles RH (D15) et coûts horaires chargés réels (D16).
* Facturation : décision D4 (facture électronique, obligatoire en septembre 2027), exemple de facture, format d'import du logiciel comptable (D20), plan de comptes et journaux ; trésorerie : import des relevés bancaires.
* Production : exemples réels de déclarations, règles de contrôle par opérateur et justificatifs attendus (D13, D14) pour affiner les contrôles.
* Import des BPU et des commandes opérateurs : fichiers réels anonymisés (le référentiel se saisit à la main d'ici là).
* Dépôt `telecom-erp-2027` créé mais pas encore accessible depuis la session de développement (autorisation de l'application GitHub de Claude, ou nouvelle session avec ce dépôt sélectionné).
* Connecteurs FMAPP, COS, ACT, logiciel comptable : moteur prêt, **fichiers d'échange réels anonymisés** attendus (5 à 10 par outil, cas normaux et anomalies).
* Mise en production : caractéristiques du serveur interne, nom DNS interne, solution VPN, cible des sauvegardes,
  serveur de courriel sortant (prérequis P1 à P4 de `docs/deployment/MISE_EN_PRODUCTION.md`).
* Reprise : fichiers de reprise réels (tiers, prestations, BPU, collaborateurs, coûts horaires) et décision D22.

## Prochaines étapes

1. Valider les décisions D1, D2, D8 à D12, D15 à D21 (et D3 à D6) ; confirmer les codes des agences et le
   découpage des centres de coûts.
2. Trancher D4 (facture électronique) avec l'expert-comptable et fournir le format d'import du logiciel comptable
   (D20), un exemple de facture et le plan de comptes.
3. Fournir les fichiers réels anonymisés FMAPP, COS, ACT et comptabilité : écriture des mappings et des tests de
   chaque connecteur.
4. Saisir l'organisation réelle (D7), les prestations, un premier BPU réel et les coûts horaires chargés pour une
   démonstration complète.
5. Mise à disposition du serveur interne (prérequis P1 à P4), installation de la préproduction.
6. Reprise des données réelles en préproduction (`REPRISE_DONNEES.md`), recette utilisateurs avec les
   utilisateurs clés, formation (`docs/user_manual/`), comité go / no-go, bascule
   (`MISE_EN_PRODUCTION.md`).
