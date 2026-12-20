# Architecture – ERP Télécom 2027

Statut : **socle livré (phase 1)**. Les choix marqués **[À VALIDER]** sont des propositions qui attendent une
décision (voir aussi `PROJECT_STATUS.md`).

## 1. Décisions figées (cadrage validé)

| Sujet | Décision |
|---|---|
| ERP | Odoo **Community 20.0** (image Docker officielle `odoo:20.0`, vérifiée : version 20.0 FINAL, Python 3.12) |
| Base de données | PostgreSQL **16** (image officielle `postgres:16`) |
| Hébergement | Serveur interne, Linux + Docker, accès par le réseau interne ou le VPN |
| Développement | Claude Code, dépôt GitHub, branches `feature/*` → `develop` → `main` |
| Comptabilité légale | Logiciel comptable actuel : Odoo **n'est pas** la comptabilité de référence |
| Échanges externes | Fichiers (CSV, XLSX, XML, JSON) d'abord ; API REST et webhooks plus tard |
| Organisation | **Une** société Odoo, plusieurs agences, plusieurs centres de coûts |
| Production | Déclaration par affaire et par site **et** par technicien et par intervention |
| Volumétrie | 20 à 50 utilisateurs, 5 M€ de CA en 2027, architecture prévue pour 10 M€ et plus |

## 2. Trois référentiels, trois propriétaires

```mermaid
flowchart LR
    subgraph OPS["Production opérateur (outils des donneurs d'ordre)"]
        FMAPP[FMAPP] --- COS[COS]
        ACT[ACT – pilotage chantiers]
    end
    subgraph ERP["Gestion opérationnelle – Odoo (référentiel central)"]
        AFF[Affaires · commandes · sites] --> PROD[Production · pointage · achats]
        PROD --> FACT[Facturation · contrôle de gestion]
    end
    subgraph COMPTA["Comptabilité légale – logiciel actuel"]
        GL[Écritures · TVA · bilan]
    end
    OPS -- "imports (fichiers)" --> ERP
    ERP -- "exports production" --> OPS
    ERP -- "export factures / avoirs / règlements" --> COMPTA
    COMPTA -- "import encaissements / rapprochement" --> ERP
```

Odoo est le référentiel central **de gestion**, mais ne devient pas propriétaire des données des outils opérateurs :
chaque objet importé garde son identifiant externe, son système source, son empreinte et son statut de
synchronisation (`telecom_exchange`). Aucun identifiant n'est supposé commun entre deux systèmes : les
correspondances passent par des tables de mapping.

## 3. Couches applicatives

| Couche | Contenu | Où |
|---|---|---|
| 1. Interface | Odoo Web (responsive, utilisable sur smartphone), tableaux de bord | vues XML des modules, `telecom_dashboard` |
| 2. Métiers | CRM & ventes, affaires, production, pointage, achats, facturation, contrôle de gestion, documents | `telecom_crm` … `telecom_document` |
| 3. Services transverses | Numérotation, workflow, audit, notifications, import/export, reporting | `telecom_core`, `telecom_exchange` |
| 4. Données | PostgreSQL (tables créées par l'ORM), filestore (pièces jointes), sauvegardes | `docker/`, `scripts/backup.sh` |

Règles de construction :

* **Jamais** de modification du cœur Odoo : tout est dans des addons (`addons/telecom/`).
* **Pas de base SQL parallèle** : tous les objets sont des modèles de l'ORM Odoo.
* **Réutiliser les objets natifs** quand ils correspondent au besoin (voir § 5), étendre plutôt que dupliquer.
* Les connecteurs (FMAPP, COS, ACT, comptabilité) sont isolés dans `telecom_exchange` : un changement de format
  chez un opérateur ne touche pas aux modèles métier.

## 4. Socle `telecom_core` (livré)

| Composant | Rôle | Utilisé par |
|---|---|---|
| Groupes et privilèges | Collaborateur < Responsable d'affaires < Directeur des opérations < Direction générale ; Contrôle de gestion / DAF ; Administrateur fonctionnel | tous les modules |
| `telecom.audit.log` | Journal d'audit **inaltérable** (ni modification ni suppression, même en superutilisateur, via l'ORM) | tous les modules |
| `telecom.audit.mixin` | Historise création, suppression et, champ par champ, les modifications des champs déclarés (anciennes et nouvelles valeurs lisibles) | modèles métier |
| `telecom.workflow.mixin` | Transitions d'état autorisées, état modifiable seulement par les actions du workflow, états verrouillés, suppression contrôlée, commentaire de transition | production, pointage, facturation… |
| `telecom.reference.mixin` | Numérotation automatique unique par `ir.sequence`, remise à zéro annuelle (ex. `NGT-2027-0001`) | affaires, déclarations, lots d'import… |
| `telecom.activity` | Référentiel des types d'activités (production, études, déplacement, attente, formation, administratif) | pointage, production |

Les règles « production facturée non modifiable » et « pas de double facturation » s'appuient sur le mixin de
workflow : l'état *Facturé* est verrouillé et n'a aucune transition sortante (seul un avoir, objet distinct,
pourra annuler).

### Particularités d'Odoo 20 prises en compte

* Les droits d'accès et les règles d'enregistrement sont unifiés dans **`ir.access`** (`security/ir.access.csv`
  avec colonnes `operation` et `domain`) : une ligne avec groupe *ajoute* un droit, une ligne sans groupe
  *restreint* pour tous. L'ancien `ir.model.access.csv` n'existe plus.
* Groupes rattachés à des **privilèges** (`res.groups.privilege`) au lieu des catégories.
* Contraintes SQL déclarées par `models.Constraint`, vues de liste `<list>`, attributs `invisible="…"`.

### Organisation `telecom_agency` (livré)

* Directions et agences dans un seul modèle hiérarchique (`telecom.agency`, `kind` = direction / agence).
* Centres de coûts rattachés à une agence, chacun avec son compte analytique dans le plan « Centres de coûts ».
* Visibilité par agence : lignes `ir.access` avec le domaine `[('agency_id', 'child_of', user.telecom_agency_ids.ids)]`
  pour le profil Collaborateur et au-dessus, sans domaine pour la Direction générale. Points propres à Odoo 20 :
  * les domaines évalués sont mis en cache **par utilisateur** (`_access_domain`, ormcache) : toute modification
    des autorisations ou de la hiérarchie vide ce cache (`telecom.agency._invalidate_access_rules`) ;
  * les droits d'écriture sont contrôlés **avant** la modification : le mixin revérifie après un changement
    d'agence, pour interdire de déplacer un document hors de son périmètre.

### Affaires `telecom_project` et référentiel `telecom_crm` (livrés)

* Une **affaire est un projet Odoo** dont le type d'affaire est renseigné ; les autres projets gardent le
  fonctionnement standard. Le numéro NGT-AAAA-NNNN, le workflow d'affaire et la visibilité par agence ne
  s'appliquent qu'aux affaires (options `_telecom_state_field`, `_telecom_locked_fields` et
  `_telecom_reference_required()` ajoutées aux mixins du socle pour les modèles natifs).
* Une **commande client est une commande de vente** Odoo liée à l'affaire (champ natif de `sale_project`) ; la
  confirmation contrôle l'affaire, le client et l'unicité du numéro de commande client.
* Une **intervention est une tâche** de l'affaire (site, technicien ou équipe, date prévue).
* Les **prix viennent des BPU** : chaque prestation a son article de vente « service » ; le BPU de l'affaire (ou, à
  défaut, le BPU actif du client) fixe le prix des lignes de devis. Devis, commandes et factures restent standard.
* Visibilité des modèles natifs : lignes de **restriction** `ir.access` (sans groupe, donc appliquées à tous) sur
  les projets, tâches et commandes, fondées sur `user.telecom_visible_agency_ids` (toutes les agences pour la
  direction générale) ; elles ne restreignent que les enregistrements liés à une affaire.
* Données financières (budgets, marges, prix des BPU) : champs et modèles réservés aux responsables d'affaires,
  à la direction des opérations, au contrôle de gestion et à la direction générale.
* Profils : Collaborateur ERP Télécom → Utilisateur Projet ; Responsable d'affaires → Administrateur Projet et
  Commercial (tous les documents).

### Production `telecom_production` et documents `telecom_document` (livrés)

* Une **déclaration de production** porte sur une affaire (et, selon le cas, un site, une intervention, une
  équipe) ; ses lignes sont des prestations du BPU dont le prix est repris de l'affaire et figé. Les quantités
  validées par le contrôle interne font foi pour la valorisation.
* Circuit : déclaration (technicien ou responsable) → contrôle et validation interne (responsable d'affaires) →
  transmission au client → acceptation (référence ou pièce) ou rejet motivé → éligible à facturation avec la
  commande client → facturée (phase 6). Chaque étape est une transition du `telecom.workflow.mixin`, historisée.
* L'agence d'une déclaration ou d'un document est celle de l'affaire (champ lié stocké) : la visibilité par
  agence s'applique sans ressaisie.
* Un **document** est une pièce jointe Odoo (champ binaire stocké en pièce jointe, donc protégé par les droits du
  document) enrichie d'un type, de rattachements et d'une chaîne de versions. Les types « requis » complètent le
  contrôle de validation de la production (`_telecom_validation_errors`).
* Les exports vers les outils des donneurs d'ordre (FMAPP, COS…) ne sont pas développés : ils attendent les
  fichiers réels (phase 7).

### Pointage `telecom_timesheet` et achats `telecom_purchase` (livrés)

* Le **pointage** est la ligne de temps native d'Odoo (`account.analytic.line`, module `hr_timesheet`), étendue :
  horaires, pause, activité, site, circuit brouillon → soumise → validée / refusée réécrit (la validation native
  est réservée à Enterprise). Seules les lignes d'affaires suivent ce circuit ; les autres projets gardent le
  pointage natif.
* Le **coût horaire chargé** vient de `telecom.employee.cost` (période de validité) à la date de la ligne, et il
  est figé sur la ligne : une hausse de coût ne revalorise pas les heures passées. Sans coût horaire connu, la
  ligne vaut 0 € et elle est signalée ; la marge de l'affaire l'affiche dans ses limites.
* Une ligne validée ne se modifie plus : la **correction** crée une contre-ligne validée (heures et coût négatifs)
  et une nouvelle ligne en brouillon, à soumettre de nouveau.
* **Imputation analytique** : depuis `telecom_project` 20.0.1.1.0, le compte du centre de coûts de l'affaire est
  porté par l'affaire (colonne du plan « Centres de coûts »). Odoo le recopie de lui-même sur les lignes de temps
  et sur les lignes d'achat : chaque coût part dans l'affaire **et** dans son centre de coûts, sans saisie.
* Les **achats et la sous-traitance** sont les commandes fournisseurs natives (`purchase`), liées à l'affaire par
  le champ natif de `project_purchase`. Un achat hors affaire (frais généraux) doit porter un centre de coûts.
  Le fournisseur marqué « sous-traitant » donne la nature de coût (sous-traitance / achats), reprise par ligne.
  L'engagé d'une affaire = commandes confirmées, hors taxes, en devise de la société.
* Chaque module qui apporte une source de coûts ou de revenus la retire de la liste « non encore intégrées » de
  la marge (`_telecom_margin_sources_missing`) et y ajoute ses propres limites (`_telecom_margin_limit_items`) :
  heures non validées, lignes sans coût horaire, demandes de prix non confirmées.
* Odoo installe automatiquement `sale_timesheet` (ventes + pointage) et `project_purchase` (projets + achats).

### Facturation `telecom_billing`, contrôle de gestion `telecom_cost_control`, tableaux de bord `telecom_dashboard` (livrés)

* La **facture** est la facture client native (`account.move`), créée par l'assistant « Facturer la production »
  à partir des seules productions facturables : une facture brouillon par commande client, une ligne par
  prestation au prix figé de la production, axes analytiques de l'affaire, taxes et unité de la ligne de commande.
  Le lien ligne de production → ligne de facture est le verrou anti-double facturation ; à la comptabilisation,
  une production entièrement facturée passe à « facturée » (état sans sortie).
* Une facture de production comptabilisée ne repasse pas en brouillon et ne s'annule pas : on la corrige par un
  **avoir** natif. Un avoir ne rend pas la production refacturable (D18). Une facture brouillon annulée ou
  supprimée libère ses productions.
* **Export comptable** : Odoo n'est pas le logiciel comptable. Un lot `telecom.accounting.export` sélectionne les
  pièces comptabilisées non encore exportées (clients, et en option fournisseurs et règlements), produit un
  fichier **FEC** (18 colonnes légales) et attend le compte rendu du logiciel comptable : le lot n'est déclaré
  « intégré » que si le nombre de pièces et le total correspondent. Un index unique empêche une pièce d'être
  dans deux lots actifs ; un rejet comptable motivé la rend de nouveau exportable. Le format FEC sera remplacé
  ou complété par le format réel du logiciel comptable dès réception d'un fichier exemple (D20).
* Le plan comptable français (`l10n_fr_account`, modèle `fr`) est requis ; le contrôle de gestion reçoit le
  groupe natif « Facturation » d'Odoo.
* **Consolidation des coûts** : la vue SQL `telecom.cost.entry` réunit heures validées, commandes fournisseurs
  confirmées (engagé) et factures fournisseurs comptabilisées (réel), avec affaire, agence, centre de coûts et
  nature. Une facture fournisseur rattachée à une commande d'affaire hérite de l'affaire.
* **Moteur de marge** : `telecom.margin.engine` est le seul endroit où CA, coûts, marges et alertes sont
  calculés ; l'affaire, les photographies quotidiennes (`telecom.margin.snapshot`) et les tableaux de bord le
  réutilisent. Les définitions sont dans `docs/business_rules/BUSINESS_RULES.md`. Les vues SQL n'étant pas
  vidées par l'ORM avant lecture, le moteur force l'écriture des données en attente.
* **Tableaux de bord** : menus DG, DAF, directeur des opérations et responsable d'affaires, construits sur les
  vues graphiques, pivots et listes natives (pas de développement JavaScript), filtrés par les droits d'agence.

### Échanges `telecom_exchange` (moteur livré, connecteurs en attente)

* Moteur universel CSV, XLSX, XML, JSON en 12 étapes (`telecom.import.batch`) : dépôt et archivage du fichier,
  empreinte SHA-256, détection du format, lecture, conversion par le mapping, contrôle des données, doublons
  (fichier et imports précédents, par clé externe), simulation de création annulée pour révéler les règles du
  modèle cible, rapport d'erreurs, validation par l'utilisateur, intégration en une seule transaction, historique
  inaltérable.
* Les connecteurs FMAPP, COS, ACT et logiciel comptable existent mais restent **« en attente de fichiers
  réels »** : aucun mapping n'est inventé. Un connecteur ne se valide qu'avec des fichiers exemples, un mapping et
  des colonnes clés. Les modèles cibles autorisés sont limités (partenaires, sites, prestations) ; production,
  heures et rapprochement comptable seront ouverts avec les formats réels.
* Les API REST futures s'ajouteront comme une autre source de lignes de lot, sans modifier les modèles métier.
* Lecture XML durcie (pas d'entités externes, pas de réseau).

## 5. Correspondance modèle logique → objets Odoo (appliquée en phase 3 – D1 à confirmer)

Le cahier des charges autorise la réutilisation des objets natifs. Correspondance retenue (en place pour les
affaires, commandes, interventions et le BPU depuis la phase 3, pour le pointage et les achats depuis la phase 5 ;
à confirmer par la décision D1) :

| Modèle logique (cahier des charges) | Implémentation proposée | Raison |
|---|---|---|
| `telecom.project` (affaire) | **`project.project` étendu** (`_inherit`) + compte analytique natif | le pointage natif (`account.analytic.line`), les tâches et l'analytique y sont déjà rattachés |
| `telecom.project.task` (intervention) | **`project.task` étendu** (site, équipe, technicien responsable) | planning, affectation, pointage par tâche natifs |
| `telecom.project.site` | nouveau modèle | n'existe pas dans Odoo |
| équipe d'intervention | nouveau modèle `telecom.team` (agence, chef d'équipe, membres) | les équipes RH natives (départements) ne correspondent pas aux équipes de chantier |
| budget d'affaire | nouveau modèle `telecom.project.budget.line` (nature, initial figé, révisé historisé) | la budgétisation analytique native est réservée à Enterprise |
| `telecom.project.order` (commande client) | **`sale.order`** lié à l'affaire ; n° de commande du client = champ natif « Référence client » | devis, BPU, facturation natifs |
| `telecom.timesheet` / `.line` | **`account.analytic.line` étendue** (site, intervention, activité, horaires, pauses, statut de validation, coût figé) | évite un second pointage ; la validation des heures (Enterprise) est réécrite dans `telecom_timesheet` |
| `telecom.employee.cost` | nouveau modèle (coût horaire chargé par période de validité) | `hr.employee.hourly_cost` n'est pas historisé |
| `telecom.cost.center` | nouveau modèle lié à un compte analytique du plan « Centres de coûts » | analytique native pour les montants, modèle propre pour l'agence, le responsable, la hiérarchie |
| opérateur | **`res.partner`** marqué opérateur (code unique) | pas de doublon des contacts |
| `telecom.service`, `telecom.price.list`, `.line` (BPU) | nouveaux modèles ; chaque prestation pointe vers un article `product.product` de type service | versions de BPU par client et par période, codes opérateur ; la facture reste une facture Odoo standard |
| `purchase.order`, `account.move`, `account.payment` | natifs, étendus (affaire, centre de coûts, lien production ↔ ligne de facture) | |

## 6. Modules et dépendances

```mermaid
flowchart TD
    CORE[telecom_core ✅] --> AGENCY[telecom_agency ✅]
    CORE --> CRM[telecom_crm ✅ référentiel]
    AGENCY --> PROJECT[telecom_project ✅]
    CRM --> PROJECT
    PROJECT --> PROD[telecom_production ✅]
    PROJECT --> TIME[telecom_timesheet ✅]
    PROJECT --> PUR[telecom_purchase ✅]
    PROJECT --> DOC[telecom_document ✅]
    TIME --> EXCHANGE[telecom_exchange ✅ moteur]
    PUR --> EXCHANGE
    PROD --> DOC
    PROD --> BILL[telecom_billing ✅]
    PUR --> CONTROL[telecom_cost_control ✅]
    TIME --> CONTROL
    BILL --> CONTROL
    CONTROL --> DASH[telecom_dashboard ✅]
```

Dépendances natives : `telecom_agency` → `analytic`, `hr` ✅ ; `telecom_crm` → `sale_management`, `uom` ✅ (`crm`
au moment du pipeline commercial) ; `telecom_project` → `project`, `sale_project`, `hr` ✅ ;
`telecom_production` → `telecom_project` ✅ ; `telecom_document` → `telecom_production` ✅ ;
`telecom_timesheet` → `telecom_project`, `hr_timesheet` ✅ ; `telecom_purchase` → `telecom_project`, `purchase`,
`project_purchase` ✅ ; `telecom_billing` → `telecom_production`, `l10n_fr_account` ✅ ;
`telecom_cost_control` → `telecom_billing`, `telecom_timesheet`, `telecom_purchase` ✅ ; `telecom_dashboard` →
`telecom_cost_control` ✅ ; `telecom_exchange` → `telecom_timesheet`, `telecom_purchase` ✅ (phase 8 : les connecteurs de reprise
visent les coûts horaires et les sous-traitants ; indépendant de la facturation, il pourra alimenter production
et heures dès que les formats réels seront connus). Aucune dépendance circulaire.

## 7. Infrastructure

```
Utilisateurs (LAN / VPN) ──HTTPS──► Nginx ──► Odoo 20 (workers) ──► PostgreSQL 16
                                      │            │
                                      │            └─ filestore (volume odoo-data)
                                      └─ /web/database/* bloqué
```

* Un seul `docker/docker-compose.yml` pour tous les environnements ; chaque environnement a son `.env`
  (`COMPOSE_PROJECT_NAME`, ports, base, secrets) : développement, tests, préproduction, production.
* Odoo n'écoute que sur `127.0.0.1` ; seuls les ports Nginx (80 → redirection, 443) sont exposés, idéalement
  uniquement sur l'interface du réseau interne ou du VPN (`HTTP_BIND`).
* Gestionnaire de bases désactivé (`list_db = False`) et bloqué par Nginx ; secrets générés et stockés dans
  `.env` (droits 600, jamais versionné).
* Sauvegarde nocturne (base + pièces jointes + empreintes SHA-256), copie hors serveur, test de restauration
  automatisable (`scripts/restore.sh --verify`).
* Supervision : `scripts/healthcheck.sh` (conteneurs, réponse HTTPS, disque, âge de la sauvegarde, connexions,
  tâches planifiées, photographie des marges, certificat), planifié ou appelé par l'outil de supervision de
  l'entreprise ; rotation des journaux des conteneurs (`docs/deployment/SUPERVISION.md`).
* Sécurité réseau et applicative détaillée dans `docs/deployment/SECURITE.md` (limitation des connexions,
  cookies sécurisés, mot de passe maître haché, service XML-RPC des bases bloqué).

## 8. Sécurité et données

* Accès par profil (groupes du socle) ; visibilité par agence et par affaire via des lignes `ir.access` avec
  domaine (`telecom_agency`, `telecom_project`). La direction générale voit tout.
* Toute modification financière ou opérationnelle importante est historisée dans le journal d'audit.
* Aucune donnée réelle dans le dépôt ni dans les tests ; fichiers d'exemple anonymisés uniquement.
* Double authentification recommandée pour tous les comptes (native Odoo).
