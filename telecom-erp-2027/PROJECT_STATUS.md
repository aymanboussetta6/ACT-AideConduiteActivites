# État du projet – ERP Télécom 2027

Mise à jour : 20/12/2026 · Phase en cours : **fin de la phase 5 (pointage, achats et sous-traitance)**

## Modules

| Module | Statut | Version | Tests |
|---|---|---|---|
| `telecom_core` | ✅ terminé | 20.0.1.1.0 | 15 tests du module + 12 tests des mixins (`test_telecom_core`) : 27/27 réussis |
| `telecom_agency` | ✅ terminé | 20.0.1.2.0 | 18 tests du module + 9 tests de visibilité (`test_telecom_agency`) : 27/27 réussis |
| `telecom_crm` | ✅ partie référentielle (opérateurs, prestations, BPU) ; pipeline commercial à venir | 20.0.1.0.0 | 12/12 réussis |
| `telecom_project` | ✅ terminé | 20.0.1.1.0 | 23/23 réussis (dont scénario financier, visibilité par agence, centre de coûts analytique) |
| `telecom_production` | ✅ terminé (exports FMAPP / COS en phase 7) | 20.0.1.0.1 | 14/14 réussis (circuit complet, droits, prix figés, rejets, scénario 80 000 € acceptés) |
| `telecom_document` | ✅ terminé | 20.0.1.0.0 | 6/6 réussis (versions, justificatifs requis, gel après validation, droits) |
| `telecom_timesheet` | ✅ terminé (D1 appliquée par défaut, à confirmer) | 20.0.1.0.0 | 9/9 réussis (durée, coût figé par période, circuit, refus, propres heures, correction, cumuls et centre de coûts, droits, heures sup.) |
| `telecom_purchase` | ✅ terminé | 20.0.1.0.0 | 4/4 réussis (imputation, règles de confirmation, engagé 40 000 € dont 30 000 € de sous-traitance, droits) |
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
| `scripts/run_tests.sh` (installation des 8 modules et de leurs modules de test sur base neuve) : 122 tests du projet ; Odoo en compte 124 avec 2 suites JavaScript du module `web` | ✅ 0 échec, 0 erreur |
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

## Non vérifié dans cet environnement

* Workflows GitHub Actions : écrits, ils s'exécuteront au premier push sur le dépôt `telecom-erp-2027`.
* Copie externe des sauvegardes (`BACKUP_REMOTE`, rsync) : dépend de la cible de l'entreprise.
* Redirection HTTP → HTTPS sur un port non standard (l'URL perd le port) : sans effet en production (443).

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
| D6 | Kit Odoo 19 réalisé précédemment (branche `claude/pointage-controle-gestion-skue3l`, dossier `erp-odoo/`) | remplacé par ce socle Odoo 20 ; le connecteur ACT ↔ Odoo de cette branche sera repris en phase 7 |

## Points bloquants

* Pointage : règles RH (D15) et coûts horaires chargés réels (D16).
* Facturation (phase 6) : décision D4, exemple de facture, format d'import du logiciel comptable, plan de comptes.
* Production : exemples réels de déclarations, règles de contrôle par opérateur et justificatifs attendus (D13, D14) pour affiner les contrôles.
* Import des BPU et des commandes opérateurs : fichiers réels anonymisés (le référentiel se saisit à la main d'ici là).
* Dépôt `telecom-erp-2027` créé mais pas encore accessible depuis la session de développement (autorisation de l'application GitHub de Claude, ou nouvelle session avec ce dépôt sélectionné).
* Phase 7 : fichiers d'échange réels anonymisés FMAPP, COS, ACT, logiciel comptable.
* Mise en production : caractéristiques du serveur interne, nom DNS interne, solution VPN, cible des sauvegardes.

## Prochaines étapes

1. Valider les décisions D1, D2, D8 à D12 (et D3 à D6) ; confirmer les codes des agences et le découpage des centres de coûts.
2. Saisir l'organisation réelle (D7), les prestations et un premier BPU réel pour une démonstration.
3. Confirmer D1 (pointage et achats sur les objets natifs), D15 à D17 ; fournir un exemple de pointage et les
   coûts horaires chargés (anonymisés pour les tests).
4. Phase 6 : `telecom_billing` (facturation de la production éligible, sans double facturation, export comptable),
   `telecom_cost_control` (scénario NGT-2027-0001 complet) et `telecom_dashboard` — nécessite D4 (facture
   électronique), un exemple de facture et le format d'import du logiciel comptable.
5. Constituer le dossier de fichiers réels anonymisés (BPU, commandes, exports FMAPP / COS / ACT, facture, export
   comptable, pointage).
