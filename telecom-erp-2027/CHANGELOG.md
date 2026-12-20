# Journal des versions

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
