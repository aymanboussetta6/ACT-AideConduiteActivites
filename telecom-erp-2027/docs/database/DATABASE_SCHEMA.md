# Schéma de données – ERP Télécom 2027

Les tables PostgreSQL sont **créées et maintenues par l'ORM Odoo** à partir des modèles Python : aucune table
n'est créée à la main. Ce document décrit les modèles ; la correspondance avec les objets natifs Odoo est
expliquée dans `docs/architecture/ARCHITECTURE.md` § 5 **[À VALIDER]**.

Légende : ✅ livré · 🟡 spécifié, à développer · 🔒 contrainte en base · 📜 historisé dans le journal d'audit.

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
| `telecom.workflow.mixin` | – (le modèle définit `state`) | transitions `_telecom_state_transitions`, états initiaux, verrouillés, supprimables |
| `telecom.reference.mixin` | `reference` (Char, 🔒 unique, non copiée) | numéro attribué par la séquence `_telecom_sequence_code` |

## 2. Organisation – `telecom_agency` ✅

| Modèle | Champs | Contraintes et comportements |
|---|---|---|
| `telecom.agency` 📜 | `name`, `code` (mis en majuscules), `kind` (direction / agence), `parent_id` (direction), `parent_path`, `complete_name` (« Direction Sud / Marseille »), `manager_id`, `partner_id` (adresse), `company_id`, `cost_center_ids`, `user_ids`, `active`, `note` | 🔒 code unique ; rattachement uniquement à une direction ; pas de boucle ; une entité qui a des rattachements reste une direction |
| `telecom.cost.center` 📜 | `code` (majuscules), `name`, `agency_id`, `manager_id`, `analytic_account_id`, `company_id`, `active`, `description` | 🔒 code unique ; 🔒 un compte analytique par centre ; appartient à une agence (pas une direction) ; compte analytique créé automatiquement dans le plan « Centres de coûts » et synchronisé (nom, code, archivage) ; suppression refusée si des imputations analytiques existent |
| `res.users` (extension) | `telecom_agency_ids` (agences ou directions autorisées, table `telecom_agency_res_users_rel`), `telecom_agency_id` (agence par défaut) | l'agence par défaut est une agence comprise dans les autorisations ; tout changement vide le cache des droits |
| `hr.employee` (extension, via le mixin) | `agency_id`, `cost_center_id`, `telecom_staff_category` (salarié, intérimaire, sous-traitant), `telecom_supplier_id` (agence d'intérim ou sous-traitant) | entreprise d'origine obligatoire pour un intérimaire ou un sous-traitant ; distinct du type de contrat RH natif (`employee_type_id`) |
| `telecom.agency.mixin` (abstrait) | `agency_id` (défaut : agence de l'utilisateur), `cost_center_id` (calculé : conservé s'il convient, sinon centre unique de l'agence) | centre de coûts ∈ agence ; agence et non direction ; après tout changement d'agence, le document doit rester dans le périmètre de l'utilisateur |
| `account.analytic.plan` (donnée) | plan « Centres de coûts » (`telecom_agency.analytic_plan_cost_centers`) | |

## 3. CRM et référentiels commerciaux – `telecom_crm` 🟡

| Modèle | Champs principaux | Contraintes |
|---|---|---|
| `res.partner` (extension) | est opérateur, code opérateur, identifiants externes | |
| `telecom.operator` | partenaire, code, systèmes utilisés (FMAPP, COS…) | 🔒 code unique |
| `telecom.service` | code prestation, libellé, unité, article `product.product` (service), activité | 🔒 code unique par opérateur |
| `telecom.price.list` | client/opérateur, contrat, version, date début/fin, état | pas de chevauchement de périodes pour un même client et contrat |
| `telecom.price.line` | BPU, prestation, prix unitaire, unité | 🔒 prestation unique par BPU |

## 4. Affaires – `telecom_project` 🟡

| Modèle | Champs principaux | Contraintes |
|---|---|---|
| `project.project` (extension = affaire) | `reference` (NGT-AAAA-NNNN), client, opérateur, agence, centre de coûts, responsable d'affaires, conducteur de travaux, budgets (vendu, production, sous-traitance, personnel), statut | 🔒 référence unique ; agence et centre de coûts requis ; centre de coûts ∈ agence 📜 |
| `sale.order` (extension = commande) | affaire (requise à la confirmation), référence commande opérateur, BPU appliqué | unicité (client, référence opérateur) pour éviter les doublons d'import |
| `telecom.project.budget` | affaire, nature (vendu, achats, RH, sous-traitance), montant initial, montant actualisé, date | 📜 |
| `telecom.project.site` | code site, nom, adresse, coordonnées GPS, opérateur, affaire, statut | 🔒 code site unique par opérateur ; affaire requise |
| `project.task` (extension = intervention) | site, équipe, technicien responsable, dates prévues | responsable requis |

## 5. Production – `telecom_production` 🟡

| Modèle | Champs principaux | Contraintes |
|---|---|---|
| `telecom.production` | `reference`, affaire, commande, site, intervention, date, équipe, statut (10 états), justificatifs | workflow + verrouillage ; 📜 |
| `telecom.production.line` | déclaration, prestation, qté commandée, qté déclarée, qté validée, prix unitaire (figé depuis le BPU), montant, ligne de facture | qté validée ≤ qté déclarée ; 🔒 une ligne de production ↔ au plus une ligne de facture |
| `telecom.production.technician` | déclaration, employé, temps, rôle | |
| `telecom.production.validation` | déclaration, validateur, date, résultat, commentaire | historique conservé |
| `telecom.production.rejection` | déclaration, origine (interne/opérateur), motif, commentaire, correction | |
| `telecom.production.export` | lot d'export, outil cible, fichier, statut | |
| `telecom.production.external.ref` | déclaration, système, identifiant externe | 🔒 (système, identifiant) unique |

États de `telecom.production` : brouillon → déclaré → en contrôle → (à corriger ↺) → validé en interne → exporté →
accepté / rejeté par l'opérateur → éligible à facturation → facturé (verrouillé).

## 6. Pointage – `telecom_timesheet` 🟡

| Modèle | Champs principaux | Contraintes |
|---|---|---|
| `account.analytic.line` (extension) | site, intervention, activité, heure début/fin, pause, heures sup., déplacement, statut (brouillon, soumis, validé, rejeté), coût horaire figé | validé = verrouillé ; correction par contre-ligne ; 📜 |
| `telecom.timesheet.validation` | lignes, validateur, date, résultat | une ligne ne peut être validée qu'une fois |
| `telecom.employee.cost` | employé, coût horaire chargé, date début, date fin | 🔒 pas de chevauchement de périodes pour un employé |

## 7. Achats, finance, contrôle de gestion 🟡

| Modèle | Module | Rôle |
|---|---|---|
| `purchase.order` / `.line` (extension) | `telecom_purchase` | affaire, site, centre de coûts ; engagement de coût |
| `account.move` / `.line` (extension) | `telecom_billing` | facture liée aux lignes de production, statut d'export comptable |
| `telecom.cost.entry` | `telecom_cost_control` | coûts consolidés par affaire / nature (salaires, sous-traitance, achats, frais) |
| `telecom.budget.line` | `telecom_cost_control` | budget initial / actualisé par nature |
| `telecom.margin.snapshot` | `telecom_cost_control` | photo périodique des marges (historique, jamais recalculée) |
| `telecom.accounting.export` | `telecom_billing` | lot d'export vers le logiciel comptable, rapprochement, rejets |

## 8. Intégration – `telecom_exchange` 🟡

| Modèle | Rôle |
|---|---|
| `telecom.connector` | système (FMAPP, COS, ACT, comptabilité), format, sens, paramètres |
| `telecom.import.batch` / `.line` | lot importé : fichier archivé, empreinte SHA-256, prévisualisation, erreurs, statut |
| `telecom.export.batch` | lot exporté : fichier, outil cible, statut |
| `telecom.external.mapping` | correspondance colonne source → champ Odoo, transformations |
| `telecom.external.reference` | (système, identifiant externe) → enregistrement Odoo, dates d'import et de mise à jour, statut, empreinte |
| `telecom.sync.log`, `telecom.integration.error` | historique et anomalies |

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
    PRICE_LIST ||--|{ PRICE_LINE : contains
    SERVICE ||--o{ PRICE_LINE : priced
    SERVICE ||--o{ PRODUCTION_LINE : declared
    CONNECTOR ||--o{ IMPORT_BATCH : receives
    IMPORT_BATCH ||--|{ IMPORT_LINE : contains
```
