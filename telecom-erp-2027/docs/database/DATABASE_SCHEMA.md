# Schéma de données – ERP Télécom 2027

Les tables PostgreSQL sont **créées et maintenues par l'ORM Odoo** à partir des modèles Python : aucune table
n'est créée à la main. Ce document décrit les modèles ; la correspondance avec les objets natifs Odoo est
expliquée dans `docs/architecture/ARCHITECTURE.md` § 5 (appliquée depuis la phase 3, décision D1 à confirmer).

Légende : ✅ livré · 🟡 spécifié, à développer · 🔒 contrainte en base · 📜 historisé dans le journal d'audit · 💶 réservé aux responsables d'affaires, à la direction et au contrôle de gestion.

## 1. Socle – `telecom_core` ✅

### `telecom.audit.log` – journal d'audit (table `telecom_audit_log`)

| Champ | Type | Notes |
|---|---|---|
| `date` | Datetime | indexé, date de l'opération |
| `user_id` | Many2one `res.users` | `ondelete=set null` |
| `user_login` | Char | identifiant figé au moment de l'opération |
| `model`, `model_description` | Char | modèle technique et libellé |
| `res_id` | Many2oneReference | identifiant de l'enregistrement concerné |
| `record_name` | Char | nom affiché au moment de l'opération |
| `operation` | Selection | `create`, `write`, `unlink`, `state`, `other` |
| `field_name`, `field_description` | Char | champ modifié (une ligne par champ) |
| `old_value`, `new_value` | Text | valeurs lisibles (libellés de sélection, noms des enregistrements liés) |
| `comment` | Text | commentaire de transition (motif de rejet, de correction…) |

Règles : création uniquement par les mixins (en sudo) ; `write` et `unlink` refusés pour tous.
Lecture : Contrôle de gestion / DAF, Direction générale, Administrateur fonctionnel.

### `telecom.activity` – types d'activités (table `telecom_activity`) 📜

| Champ | Type | Notes |
|---|---|---|
| `name` | Char traduisible | requis |
| `code` | Char | requis, 🔒 unique |
| `category` | Selection | production, études, déplacement, attente, formation, administratif, autre |
| `is_productive`, `is_billable` | Boolean | indicateurs de productivité et de facturation |
| `sequence`, `active`, `description` | | |

### Mixins (sans table)

| Mixin | Champs ajoutés | Comportement |
|---|---|---|
| `telecom.audit.mixin` | – | historise création, suppression et modifications des champs de `_telecom_audit_fields` |
| `telecom.workflow.mixin` | – (le modèle définit `state`, ou un autre champ désigné par `_telecom_state_field`) | transitions `_telecom_state_transitions`, états initiaux, verrouillés, supprimables ; `_telecom_locked_fields` pour ne figer que certains champs (modèles natifs) |
| `telecom.reference.mixin` | `reference` (Char, 🔒 unique, non copiée) | numéro attribué par la séquence `_telecom_sequence_code` ; `_telecom_reference_required()` pour ne numéroter qu'une partie des enregistrements (affaires parmi les projets) |

## 2. Organisation – `telecom_agency` ✅

| Modèle | Champs | Contraintes et comportements |
|---|---|---|
| `telecom.agency` 📜 | `name`, `code` (mis en majuscules), `kind` (direction / agence), `parent_id` (direction), `parent_path`, `complete_name` (« Direction Sud / Marseille »), `manager_id`, `partner_id` (adresse), `company_id`, `cost_center_ids`, `user_ids`, `active`, `note` | 🔒 code unique ; rattachement uniquement à une direction ; pas de boucle ; une entité qui a des rattachements reste une direction |
| `telecom.cost.center` 📜 | `code` (majuscules), `name`, `agency_id`, `manager_id`, `analytic_account_id`, `company_id`, `active`, `description` | 🔒 code unique ; 🔒 un compte analytique par centre ; appartient à une agence (pas une direction) ; compte analytique créé automatiquement dans le plan « Centres de coûts » et synchronisé (nom, code, archivage) ; suppression refusée si des imputations analytiques existent |
| `res.users` (extension) | `telecom_agency_ids` (agences ou directions autorisées, table `telecom_agency_res_users_rel`), `telecom_agency_id` (agence par défaut), `telecom_visible_agency_ids` (calculé, non stocké : toutes les agences pour la direction générale, sinon les autorisées et leurs rattachées) | l'agence par défaut est une agence comprise dans les autorisations ; tout changement vide le cache des droits |
| `hr.employee` (extension, via le mixin) | `agency_id`, `cost_center_id`, `telecom_staff_category` (salarié, intérimaire, sous-traitant), `telecom_supplier_id` (agence d'intérim ou sous-traitant) | entreprise d'origine obligatoire pour un intérimaire ou un sous-traitant ; distinct du type de contrat RH natif (`employee_type_id`) ; lecture par les collaborateurs ERP Télécom limitée aux employés de leurs agences (choix des techniciens) |
| `telecom.agency.mixin` (abstrait) | `agency_id` (défaut : agence de l'utilisateur), `cost_center_id` (calculé : conservé s'il convient, sinon centre unique de l'agence) | centre de coûts ∈ agence ; agence et non direction ; après tout changement d'agence, le document doit rester dans le périmètre de l'utilisateur |
| `account.analytic.plan` (donnée) | plan « Centres de coûts » (`telecom_agency.analytic_plan_cost_centers`) | |

## 3. Référentiel commercial – `telecom_crm` ✅ (partie référentielle)

| Modèle | Champs | Contraintes et comportements |
|---|---|---|
| `res.partner` (extension) | `telecom_is_operator`, `telecom_operator_code` (majuscules) | 🔒 code opérateur unique. Pas de modèle `telecom.operator` séparé : un opérateur est un contact marqué (règle « ne pas dupliquer un modèle natif ») |
| `telecom.service` 📜 | `code` (majuscules), `name`, `uom_id`, `activity_id`, `product_id` (article service créé automatiquement), `description`, `active` | 🔒 code unique ; 🔒 un article par prestation ; nom, code, unité et archivage recopiés sur l'article |
| `product.product` (extension) | `telecom_service_ids` (inverse) | |
| `telecom.price.list` (BPU) 📜 | `name`, `partner_id` (client), `operator_id`, `contract_ref`, `version`, `previous_id`, `date_start`, `date_end`, `state` (brouillon / actif / clos), `company_id`, `line_ids`, `note` | workflow (mixin) : brouillon → actif → clos ; actif et clos figés (sauf fin de validité et notes) ; activation impossible sans prix ; pas de chevauchement entre BPU actifs d'un même client, opérateur et contrat ; nouvelle version = copie en brouillon, son activation clôt la précédente la veille |
| `telecom.price.line` 📜 | `price_list_id`, `sequence`, `service_id`, `external_code` (code du BPU client), `name`, `uom_id` (de la prestation), `price_unit` | 🔒 prestation unique par BPU ; création, modification, suppression seulement si le BPU est en brouillon |
| `sale.order` (extension) | `telecom_price_list_id` (BPU appliqué, proposé d'après l'affaire puis le client et la date) | changer de BPU sur un devis recalcule les prix |
| `sale.order.line` (extension) | `telecom_price_line_id` (calculé) | prix unitaire repris du BPU (converti en unité et devise si besoin), sinon liste de prix Odoo |

Hors périmètre phase 3 (CRM « en continu », priorité 2) : opportunités, pipeline, relances, import des BPU (formats à recevoir).

## 4. Affaires – `telecom_project` ✅

| Modèle | Champs | Contraintes et comportements |
|---|---|---|
| `project.project` (extension = affaire) 📜 | `telecom_affair_type` (client / interne ; vide = projet standard), `reference` (NGT-AAAA-NNNN), `telecom_state` (à lancer, en cours, suspendue, travaux terminés, clôturée, annulée), `agency_id`, `cost_center_id`, `partner_id` (client), `telecom_operator_id`, `telecom_price_list_id`, `user_id` (responsable d'affaires), `telecom_works_manager_id` (conducteur de travaux), `telecom_client_ref`, `telecom_site_ids`, `telecom_budget_line_ids` ; calculés : commandes confirmées, montant commandé HT, budgets initial et révisé, marges et taux, limites du calcul | 🔒 référence unique, attribuée par la séquence `telecom.affair` (préfixe modifiable) ; agence et centre de coûts requis, client requis pour une affaire client ; workflow historisé ; affaire clôturée ou annulée : champs métier figés ; suppression seulement « à lancer » ; une affaire numérotée ne redevient pas un projet standard ; visibilité interne par défaut (pas d'accès portail automatique du client) ; indicateurs financiers réservés aux responsables et au contrôle de gestion |
| `telecom.project.budget.line` 📜 | `project_id`, `agency_id` (stocké), `nature` (main-d'œuvre, sous-traitance, achats et matériel, engins et véhicules, déplacements, autres), `name`, `initial_amount`, `current_amount`, `note` (justification) | saisie sur une affaire uniquement ; à lancer : budget révisé = budget initial ; après lancement : initial figé, révisions historisées, plus de suppression ; affaire clôturée / annulée : figé |
| `sale.order` (extension = commande client) | `project_id` (affaire, natif `sale_project`), `telecom_agency_id` (stocké, agence de l'affaire), `client_order_ref` (n° de commande du client, natif) | confirmation refusée sans affaire, avec un projet standard, une affaire d'un autre client, une affaire clôturée ou annulée ; une commande confirmée garde son affaire ; n° de commande client unique par client (hors commandes annulées) ; BPU de l'affaire prioritaire |
| `telecom.project.site` 📜 | `name`, `code` (majuscules), `project_id`, `agency_id` (stocké), `partner_id`, `operator_ref`, `street`, `zip`, `city`, `latitude`, `longitude`, `status`, `task_ids`, `note`, `active` | 🔒 code unique par affaire ; affaire obligatoire ; coordonnées GPS valides |
| `telecom.team` 📜 | `name`, `agency_id`, `cost_center_id` (mixin agence), `leader_id`, `member_ids` (employés), `active`, `note` | agence (pas direction) requise ; chef d'équipe parmi les membres |
| `project.task` (extension = intervention) 📜 | `telecom_is_affair`, `telecom_agency_id` (stockés), `telecom_is_intervention` (coché par défaut sur une affaire), `telecom_site_id`, `telecom_technician_id`, `telecom_team_id`, `telecom_date_planned` | intervention : affaire, et technicien ou équipe, obligatoires ; le site appartient à l'affaire de la tâche |
| `ir.sequence` (donnée) | `telecom_project.seq_telecom_affair` : `NGT-%(range_year)s-`, 4 chiffres, plages annuelles | |

Visibilité par agence sur les modèles natifs : lignes de restriction `ir.access` (sans groupe) sur
`project.project`, `project.task` et `sale.order`, fondées sur `user.telecom_visible_agency_ids` ; les projets,
tâches et devis sans affaire ne sont pas restreints.

## 5. Production – `telecom_production` ✅ et documents – `telecom_document` ✅

| Modèle | Champs principaux | Contraintes |
|---|---|---|
| `telecom.production` 📜 | `reference` (PROD-AAAA-NNNNN), affaire, agence et centre de coûts (de l'affaire, stockés), client, opérateur, commande client 💶, site, intervention, équipe, date de réalisation, déclarée par / le, validée par / le, transmise le, acceptée le, référence et pièce d'acceptation, montants déclaré et validé 💶, commentaire | workflow (11 états) ; verrouillée dès la validation interne (commentaire seul modifiable) ; site, intervention, commande ∈ affaire ; commande confirmée ; pas de création sur affaire clôturée / annulée ; affaire modifiable seulement en brouillon ; suppression en brouillon seulement |
| `telecom.production.line` 📜 | déclaration, prestation, unité, qté déclarée, qté validée, ligne de BPU, origine du prix (BPU / manuel), prix unitaire 💶 figé, montants 💶, ligne de commande 💶, ligne de facture 💶, commentaire | qté ≥ 0 ; qté validée ≤ qté déclarée ; 🔒 une ligne de facture ↔ au plus une ligne de production ; modifiable en brouillon / à corriger (sauf qté validée), en contrôle (qté validée et commentaire seulement), puis plus du tout |
| `telecom.production.technician` | déclaration, employé, catégorie de personnel, rôle (chef / équipier), heures | 🔒 (déclaration, employé) unique ; modifiable en brouillon / à corriger ; repris de l'intervention (technicien, membres de l'équipe) |
| `telecom.production.rejection` | déclaration, origine (interne / client), motif, commentaire, auteur, date | inaltérable (ni modification ni suppression) |
| `telecom.production.rejection.reason` | code (unique), libellé | données de base : QTE, JUST, QUAL, HORS, AUTRE |
| `telecom.document.type` 📜 | code (unique), libellé, rattachement (affaire / site / déclaration), requis pour valider une déclaration, types d'activité concernés, consignes | « requis » seulement pour un rattachement à la déclaration ; données de base : PHOTO, CRI, DOE, PLAN, PV, AUTRE (aucun requis par défaut) |
| `telecom.document` 📜 | titre, type, affaire, agence et centre de coûts (de l'affaire, stockés), site, intervention, déclaration, fichier (pièce jointe), date, version, version précédente, remplacé par, état (en vigueur / remplacé), commentaire | site, intervention, déclaration ∈ affaire ; rattachement exigé par le type ; fichier et rattachements non modifiables (nouvelle version) ; versions remplacées conservées ; figé quand la déclaration est validée |

États de `telecom.production` : brouillon → déclarée → en contrôle → (à corriger ↺) → validée en interne →
transmise au client → acceptée / rejetée par le client (→ à corriger) → éligible à facturation → facturée
(verrouillée) ; annulée depuis brouillon, à corriger ou rejetée.

Cumuls sur l'affaire (`project.project`, 💶) : production en cours de validation, acceptée, facturée, acceptée non
facturée, nombre de déclarations ; nombre de documents en vigueur.

Écarts avec l'avant-projet : l'historique de validation est porté par la déclaration (validée par / le) et par le
journal d'audit des changements d'état, sans modèle `telecom.production.validation` séparé ; l'état « exporté »
s'appelle « transmise au client » ; les lots d'export et les références externes (`telecom.production.export`,
`.external.ref`) viendront avec `telecom_exchange` (phase 7), sur les formats réels.

## 6. Pointage – `telecom_timesheet` ✅

| Modèle | Champs principaux | Contraintes |
|---|---|---|
| `account.analytic.line` (extension de la ligne de temps native) | affaire (`project_id`), intervention (`task_id`), agence et centre de coûts (repris de l'affaire, stockés), site (repris de l'intervention, modifiable), activité, heures de début et de fin, pause, durée calculée, statut (brouillon, soumise, validée, refusée), date de soumission, validateur et date de validation, motif de refus, coût horaire figé 🔒 (finance, direction), « coût horaire manquant », ligne corrigée / contre-ligne | durée = fin − début − pause (fin avant début = passage de minuit) ; site de l'affaire et de l'intervention ; soumise / validée = verrouillée ; correction par contre-ligne validée + nouvelle ligne en brouillon, une seule fois ; suppression seulement en brouillon ou refusée ; 📜 |
| `telecom.employee.cost` | employé, coût horaire chargé, date de début, date de fin, note | 🔒 finance et direction seulement ; coût > 0 ; pas de chevauchement de périodes pour un employé ; 📜 |
| `telecom.timesheet.week` (vue SQL, lecture seule) | employé, agence, semaine, heures, heures validées, heures de référence (société), heures supplémentaires | heures de toutes les lignes d'affaires sauf refusées |
| `telecom.activity` (extension) | « intervention obligatoire au pointage » | – |
| `res.company` (extension) | heures hebdomadaires de référence (35 h par défaut) | – |
| `project.project` (extension, calculé) | heures validées / en attente, main-d'œuvre validée / en attente 🔒, lignes sans coût horaire | – |

Pas de modèle séparé de validation : le statut, le validateur et la date sont sur la ligne, chaque changement est
dans le journal d'audit.

## 7. Achats ✅, facturation ✅ et contrôle de gestion ✅

| Modèle | Module | Rôle |
|---|---|---|
| `purchase.order` / `.line` (extension) ✅ | `telecom_purchase` | affaire (`project_id` natif de `project_purchase`), agence, centre de coûts (celui de l'affaire, ou choisi pour un achat de frais généraux), nature de coût (sous-traitance si le fournisseur est sous-traitant, achats sinon, modifiable par ligne) ; analytique de l'affaire ou du centre de coûts ; affaire et centre figés après confirmation ; engagé = commandes confirmées, hors taxes |
| `res.partner` (extension) ✅ | `telecom_purchase` | « sous-traitant » |
| `account.move` (extension) ✅ | `telecom_billing` (+ `telecom_cost_control`) | affaire (calculée depuis les lignes : production, commande client, ou commande fournisseur pour une facture d'achat) et agence stockées ; productions facturées ; statut d'export comptable (à exporter, dans un lot, exportée, rejetée) ; une facture de production comptabilisée ne repasse pas en brouillon ; une pièce dans un lot ou exportée non plus |
| `account.move.line` (extension) ✅ | `telecom_billing` | lignes de production facturées (inverse du lien unique ligne de production → ligne de facture 🔒) ; article, quantité, prix, remise et unité figés sur une ligne liée |
| `telecom.production` (extension) ✅ | `telecom_billing` | factures, « en cours de facturation » (déjà sur une facture brouillon) |
| `project.project` (extension, calculé) ✅ | `telecom_billing` / `telecom_cost_control` | facturé HT, encaissé TTC, échu impayé, factures brouillon 💶 ; indicateurs du moteur de marge 💶 |
| `telecom.billing.wizard` ✅ | `telecom_billing` | assistant : productions facturables d'une affaire → une facture brouillon par commande client |
| `telecom.accounting.export` / `.line` ✅ | `telecom_billing` | lot d'export (EXPC-AAAA-NNNN) : pièces jusqu'à une date, factures fournisseurs et règlements en option, fichier FEC, totaux débit / crédit, compte rendu du logiciel comptable (nombre, total), écart de rapprochement ; ligne par pièce (dans le lot, exportée, rejetée avec motif, annulée) ; 🔒 une pièce dans un seul lot actif |
| `telecom.cost.entry` (vue SQL, lecture seule) ✅ | `telecom_cost_control` | coûts consolidés : heures validées, lignes de commandes fournisseurs confirmées, lignes de factures fournisseurs comptabilisées ; affaire, agence, centre de coûts, nature, engagé / réel, non affecté |
| `telecom.margin.engine` (sans table) ✅ | `telecom_cost_control` | règles de calcul centralisées (CA, coûts, marges, alertes) |
| `telecom.margin.snapshot` ✅ | `telecom_cost_control` | photographie quotidienne ou à la demande de tous les indicateurs, alertes et limites d'une affaire ; dernière photographie marquée ; jamais modifiée (hors marque « dernière ») ni supprimée |
| `res.company` (extension) ✅ | `telecom_cost_control` | délai de facturation (30 jours), heures hebdomadaires maximum (48 h) |

Le budget par nature reste `telecom.project.budget.line` (`telecom_project`, phase 3) : pas de second modèle de
budget.

## 8. Intégration – `telecom_exchange` ✅ (moteur) · connecteurs en attente de fichiers réels

| Modèle | Rôle |
|---|---|
| `telecom.connector` | système (FMAPP, COS, ACT, comptabilité, autre), état (en attente de fichiers réels, brouillon, validé), modèle cible (parmi une liste autorisée : partenaires, sites, prestations, lignes de BPU, employés, coûts horaires ; jamais de pièce financière), format (détection automatique, CSV, XLSX, XML, JSON), encodage, séparateur, ligne d'en-tête, chemin des enregistrements, colonnes clés, conduite face aux doublons (ignorer, mettre à jour), fichiers exemples |
| `telecom.external.mapping` | colonne source → champ cible, obligatoire, transformation (espaces, majuscules, minuscules), format de date, champ de recherche pour un lien et filtre de recherche (domaine, contrôlé à l'enregistrement : ex. BPU en brouillon seulement), valeur par défaut |
| `telecom.import.batch` / `.line` | lot IMP-AAAA-NNNN : fichier archivé, empreinte SHA-256, format détecté, lignes (valeurs brutes, valeurs converties, clé externe, état, messages), compteurs, rapport d'erreurs CSV, statut (brouillon, prévisualisé, intégré, échec, annulé) |
| `telecom.integration.error` | anomalie d'un lot (ligne, colonne, message) |
| `telecom.export.batch` | lot EXP-AAAA-NNNN : enregistrements du modèle cible (filtre), colonnes du mapping, fichier CSV ou JSON |
| `telecom.external.reference` | (connecteur, modèle, clé externe) → enregistrement 🔒 unique ; lot d'origine, dates |
| `telecom.sync.log` | historique inaltérable des échanges (dépôt, prévisualisation, intégration, échec, export) |

Connecteurs de reprise (`system = reprise`, phase 8) : `REPRISE-TIERS`, `-PRESTATIONS`, `-BPU`, `-COLLABORATEURS`,
`-COUTS`, `-SITES`, créés en brouillon avec leur fichier modèle (`telecom_exchange/data/reprise/`), voir
`docs/recette/REPRISE_DONNEES.md`.

Les API REST futures s'ajouteront comme une nouvelle source d'un lot (mêmes contrôles, mêmes références
externes), sans toucher aux modèles métier.

## 9. Relations principales

```mermaid
erDiagram
    AGENCY ||--o{ COST_CENTER : owns
    AGENCY ||--o{ PROJECT : manages
    COST_CENTER ||--o{ PROJECT : finances
    PARTNER ||--o{ PROJECT : "client of"
    PROJECT ||--o{ SALE_ORDER : receives
    PROJECT ||--o{ SITE : contains
    SITE ||--o{ TASK : hosts
    TASK ||--o{ PRODUCTION : generates
    PRODUCTION ||--|{ PRODUCTION_LINE : contains
    PRODUCTION ||--o{ PRODUCTION_TECHNICIAN : involves
    PRODUCTION_LINE |o--o| INVOICE_LINE : "invoiced by"
    EMPLOYEE ||--o{ ANALYTIC_LINE : records
    TASK ||--o{ ANALYTIC_LINE : tracks
    PROJECT ||--o{ PURCHASE_ORDER : incurs
    PARTNER ||--o{ PRICE_LIST : "BPU of"
    PRICE_LIST ||--o{ PROJECT : "applies to"
    PRICE_LIST ||--o{ SALE_ORDER : prices
    PROJECT ||--o{ BUDGET_LINE : budgets
    TEAM ||--o{ TASK : "responsible for"
    EMPLOYEE ||--o{ TASK : "responsible for"
    PRICE_LIST ||--|{ PRICE_LINE : contains
    SERVICE ||--o{ PRICE_LINE : priced
    SERVICE ||--o{ PRODUCTION_LINE : declared
    CONNECTOR ||--o{ IMPORT_BATCH : receives
    IMPORT_BATCH ||--|{ IMPORT_LINE : contains
    CONNECTOR ||--o{ EXTERNAL_REFERENCE : identifies
    SALE_ORDER ||--o{ INVOICE : "invoiced by"
    INVOICE ||--|{ INVOICE_LINE : contains
    ACCOUNTING_EXPORT ||--|{ ACCOUNTING_EXPORT_LINE : contains
    INVOICE ||--o{ ACCOUNTING_EXPORT_LINE : "exported in"
    PROJECT ||--o{ MARGIN_SNAPSHOT : "history of"
```
