# Journal des versions

## 0.8.0 – 20/12/2026 – Phase 8 : recette, sécurité, performance, reprise, mise en production

* Recette : module de test `test_telecom_acceptance` – chaîne de bout en bout couvrant les critères d'acceptation
  1 à 13 du cahier des charges avec un utilisateur de chaque profil et d'une autre agence ; audit des droits (tous
  les modèles, aucun accès portail ou public, aucun montant lisible par le technicien, modèles sensibles
  réservés) ; procédure de reprise. Rapport : `docs/recette/RECETTE.md`.
* Correction : une nouvelle version de BPU ne prend plus le nom « … (copy) » (`telecom_crm` 20.0.1.0.1).
* Sécurité : mots de passe de 12 caractères (`auth_password_policy`), double authentification disponible et
  activable pour tous (`auth_totp_mail`, `TOTP_POLICY`), blocage après 5 échecs, déconnexion après 12 h
  d'inactivité (paramètres appliqués par `deployment.sh`) ; Nginx : limitation des tentatives de connexion,
  cookie de session `Secure` / `SameSite`, version masquée, service XML-RPC des bases bloqué ; mot de passe maître
  haché dans la configuration. `docs/deployment/SECURITE.md`.
* Reprise de données (`telecom_exchange` 20.0.1.1.0) : six connecteurs `REPRISE-*` (tiers, prestations, prix des
  BPU, collaborateurs, coûts horaires, sites) créés en brouillon avec leurs modèles de fichiers fictifs ; filtre de
  recherche contrôlé sur les liens (ex. BPU en brouillon) ; le module dépend désormais du pointage et des achats.
  `docs/recette/REPRISE_DONNEES.md`.
* Performance : générateur de volumétrie fictive et mesures (`scripts/perf/`) ; 1 000 affaires, toutes les
  mesures dans les cibles.
* Exploitation : `scripts/healthcheck.sh` (contrôle de santé), rotation des journaux des conteneurs,
  `docs/deployment/SUPERVISION.md`, plan de bascule `docs/deployment/MISE_EN_PRODUCTION.md`, manuels utilisateurs
  par profil (`docs/user_manual/`).
* 9 nouveaux tests ; 153 tests au total, tous verts (Odoo en compte 155 avec 2 suites web).

## 0.7.0 – 20/12/2026 – Phase 7 : moteur d'échange (connecteurs en attente de fichiers réels)

* Module `telecom_exchange` 20.0.1.0.0 : moteur d'import CSV, XLSX, XML, JSON en 12 étapes (lot IMP-AAAA-NNNN :
  fichier archivé et empreinte SHA-256, détection du format, mapping colonne → champ avec transformations,
  prévisualisation, contrôles, doublons dans le fichier et avec les imports précédents, simulation des règles du
  modèle cible, rapport d'erreurs CSV, validation par l'utilisateur, intégration tout ou rien, refus d'un fichier
  déjà intégré, reprise après échec) ; références externes uniques par connecteur ; export générique CSV / JSON ;
  journal des échanges inaltérable ; lecture XML sans entités externes ni réseau.
* Connecteurs FMAPP, COS, ACT et logiciel comptable créés à l'état « en attente de fichiers réels », sans mapping :
  aucun format n'est supposé. Configuration réservée à l'administrateur fonctionnel ; imports et exports pour le
  contrôle de gestion et la direction des opérations.
* 7 nouveaux tests (sur un connecteur fictif).

## 0.6.0 – 20/12/2026 – Phase 6 : facturation, contrôle de gestion, tableaux de bord

* Module `telecom_billing` 20.0.1.0.0 : facturation de la production facturable (une facture par commande client,
  une ligne par prestation au prix figé, analytique de l'affaire), anti-double facturation (lien unique, facture
  de production comptabilisée non remise en brouillon, correction par avoir), affaire et agence sur les factures,
  facturé / encaissé / échu sur l'affaire, lots d'export comptable au format FEC avec rapprochement, rejets
  motivés et interdiction de la double exportation ; visibilité des factures par agence ; menus « Facturation ».
* Module `telecom_cost_control` 20.0.1.0.0 : consolidation des coûts (heures validées, achats confirmés, factures
  fournisseurs), coûts non affectés, moteur de marge centralisé (CA commandé, produit, accepté, facturé,
  encaissé ; coûts engagés et réels ; marges initiale, budgétée actualisée, sur production acceptée, réelle ;
  taux ; écart au budget), alertes (budget, marge négative, production non facturée, retard de facturation,
  pointages excessifs, impayés), photographies de marge quotidiennes inaltérables ; menus « Contrôle de gestion ».
  Limite ajoutée : production ou facturation sans aucun coût enregistré.
* Module `telecom_dashboard` 20.0.1.0.0 : tableaux de bord DG, DAF, directeur des opérations, responsable
  d'affaires (graphiques, pivots, listes natives) réservés à chaque profil.
* Scénario financier NGT-2027-0001 entièrement testé de bout en bout.
* 15 nouveaux tests ; 144 tests au total, tous verts (plus 2 suites web d'Odoo).

## 0.5.0 – 20/12/2026 – Phase 5 : pointage, achats et sous-traitance

* Module `telecom_timesheet` 20.0.1.0.0 : pointage sur la ligne de temps native (`account.analytic.line`) avec
  heures de début et de fin, pause, durée calculée (travail de nuit compris), activité, site repris de
  l'intervention ; circuit brouillon → soumise → validée / refusée (refus motivé, pas de validation de ses
  propres heures), lignes verrouillées après soumission, correction par contre-ligne ; coûts horaires chargés
  par période (`telecom.employee.cost`, réservés au contrôle de gestion et à la direction) figés sur chaque
  ligne, lignes sans coût signalées ; rapport hebdomadaire des heures et heures supplémentaires (référence de
  la société, 35 h par défaut) ; heures et main-d'œuvre validées / en attente sur l'affaire ; visibilité par
  agence ; menus « Pointage ».
* Module `telecom_purchase` 20.0.1.0.0 : commandes fournisseurs liées à l'affaire (ou à un centre de coûts pour
  les frais généraux), confirmation refusée sur une affaire clôturée ou annulée, affaire et centre figés après
  confirmation, fournisseurs « sous-traitants », nature de coût sous-traitance / achats par ligne, engagé
  d'achats et de sous-traitance sur l'affaire (réservé aux responsables), visibilité par agence ; menus
  « Achats ».
* `telecom_project` 20.0.1.1.0 : le compte analytique du centre de coûts est porté par l'affaire (et recopié par
  Odoo sur les heures et les achats) ; migration des affaires existantes ; limites de la marge alimentées par
  chaque module (sources non encore intégrées, heures non validées, lignes sans coût, demandes de prix).
* `telecom_production` 20.0.1.0.1 : adaptation au nouveau calcul des limites de la marge.
* 14 nouveaux tests (122 au total).

## 0.4.0 – 20/12/2026 – Phase 4 : production et justificatifs

* Module `telecom_production` 20.0.1.0.0 : déclarations de production (numéro PROD-AAAA-NNNNN, affaire, site,
  intervention, équipe, techniciens repris de l'intervention), lignes de prestations au prix du BPU de l'affaire
  figé à la saisie (prix manuel d'un responsable hors BPU), circuit brouillon → déclarée → en contrôle →
  à corriger → validée en interne → transmise au client → acceptée / rejetée → éligible à facturation → facturée
  (verrouillée), quantités validées ≤ déclarées, rejets motivés et inaltérables, acceptation client avec
  référence ou pièce justificative, montants réservés aux responsables, cumuls de production sur l'affaire,
  visibilité par agence.
* Module `telecom_document` 20.0.1.0.0 : types de documents configurables (photos, compte rendu, DOE, plan, PV…),
  documents rattachés à l'affaire, au site, à l'intervention ou à la déclaration, versions (fichier jamais
  modifié, versions remplacées conservées), justificatifs exigés à la validation pour les types marqués requis,
  justificatifs figés après validation.
* `telecom_agency` 20.0.1.2.0 : lecture des employés de leurs agences par les collaborateurs ERP Télécom (Odoo 20
  la réserve aux utilisateurs RH ; nécessaire pour choisir les techniciens).
* 21 nouveaux tests (108 au total).

## 0.3.0 – 19/12/2026 – Phase 3 : affaires, commandes, référentiel BPU

* Module `telecom_crm` 20.0.1.0.0 (partie référentielle) : opérateurs (contacts marqués, code unique),
  prestations avec article de vente « service » automatique, BPU versionnés (brouillon → actif → clos, prix figés
  une fois actifs, pas de chevauchement, nouvelle version qui clôt la précédente), prix des devis repris du BPU.
* Module `telecom_project` 20.0.1.0.0 : affaires sur les projets Odoo (numéro NGT-AAAA-NNNN par séquence annuelle
  modifiable, type client / interne, agence, centre de coûts, opérateur, BPU, conducteur de travaux, cycle de vie
  historisé), budget de coûts par nature (initial figé au lancement, révisions historisées), marge prévisionnelle
  avec ses limites, commandes clients contrôlées (affaire du même client obligatoire, n° de commande client
  unique), sites, équipes, interventions (technicien ou équipe obligatoire), visibilité par agence des projets,
  tâches, commandes et sites, données financières réservées.
* `telecom_core` 20.0.1.1.0 : options des mixins pour les modèles natifs (champ d'état renommé, verrouillage
  partiel, numérotation conditionnelle).
* `telecom_agency` 20.0.1.1.0 : agences visibles de chaque utilisateur (`telecom_visible_agency_ids`), cache des
  droits vidé aussi à la création ou suppression d'une agence.
* Configuration Odoo : option `log_db` invalide retirée du modèle `config/odoo.conf.example`.
* 35 nouveaux tests (87 au total).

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
