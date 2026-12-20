# Organisation réelle – PJ Telecom

Informations communiquées le 19/12/2026 (décision D7). Ce document confronte l'organisation réelle au modèle de
l'ERP et liste ce qui reste à confirmer **avant toute saisie** dans l'instance de production.

## 1. Informations reçues

| Élément | Valeur |
|---|---|
| Société | **PJ Telecom** (une seule société Odoo) |
| Agences actuelles | **Rosny-sous-Bois** (93), **Villepinte** (93) |
| Sociétés sous-traitantes | **Next Generation Telecom** (NGT), et d'autres |
| Centre de coûts et sous-traitant | **Intercom Consulting** (Tunis) |
| Métiers de PJ Telecom | Mobile (2G → 5G), fibre optique, bornes électriques, vidéosurveillance, sécurité incendie |

## 2. Correspondance avec l'ERP

| Réalité | Dans l'ERP | Adapté sans développement ? | À confirmer |
|---|---|---|---|
| PJ Telecom | société Odoo (`COMPANY_NAME` dans `.env`) | ✅ | – |
| Agences Rosny-sous-Bois, Villepinte | `telecom.agency` de type « agence » ; direction facultative au-dessus | ✅ | codes (proposition : `ROS`, `VIL`), responsable de chaque agence, utilité d'une direction commune |
| Centres de coûts | `telecom.cost.center` rattachés à une agence (compte analytique automatique) | ✅ | découpage : un centre par agence, ou par agence et par métier (voir § 3) |
| Next Generation Telecom et autres sous-traitants | contacts fournisseurs ; leurs intervenants = employés de catégorie « sous-traitant » rattachés à leur société (RG-26) ; commandes de sous-traitance en phase 5 | ✅ | liste des sous-traitants ; leurs intervenants pointent-ils dans l'ERP ? |
| Intercom Consulting (Tunis) | contact fournisseur (Tunisie) **et** centre de coûts | ⚠️ un centre de coûts doit appartenir à une agence (§ 4) | rôle exact, voir § 4 |
| Les 5 métiers | **pas encore modélisés** : les « types d'activités » actuels décrivent la nature du travail (production, étude, déplacement…), pas le métier | ❌ décision structurante (§ 3) | choix de modélisation |
| Préfixe des affaires « NGT » | séquence `NGT-AAAA-NNNN` modifiable | ✅ (paramétrage) | « NGT » correspond à Next Generation Telecom, sous-traitant : quel préfixe pour les affaires de PJ Telecom ? (D2) |

## 3. Les métiers (décision D10)

Les cinq métiers sont un axe d'analyse à part entière : marge par métier, chiffre d'affaires par métier,
compétences et habilitations différentes (IRVE pour les bornes, APSAD / SSI pour la sécurité incendie…).

| Option | Description | Avantages | Limites |
|---|---|---|---|
| **A (recommandée)** | Un champ **Métier** obligatoire sur l'affaire (référentiel `telecom.business.line`) et un plan analytique « Métiers » ; centres de coûts par agence | marges par agence **et** par métier sans multiplier les centres ; une affaire = un métier | une affaire multi-métiers doit être découpée en plusieurs affaires |
| B | Centres de coûts = agence × métier (ex. `ROS-FO`, `VIL-MOB`) | aucun développement | 10 centres dès aujourd'hui, 15 avec une 3ᵉ agence ; analyse par métier par regroupement manuel |

## 4. Intercom Consulting (Tunis) (décision D11)

Le modèle actuel impose qu'un centre de coûts appartienne à une agence. Trois façons de le représenter :

| Option | Description |
|---|---|
| **a (recommandée si Intercom travaille comme un pôle de PJ)** | une entité de type agence « Intercom Consulting – Tunis » avec son centre de coûts : ses intervenants (catégorie sous-traitant, rattachés à Intercom) et ses coûts sont suivis comme ceux d'une agence, avec la même visibilité par agence |
| b | un centre de coûts « Intercom » rattaché à l'agence qui pilote ses travaux (Rosny ou Villepinte) |
| c | autoriser les centres de coûts hors agence (développement) |

Questions associées : que fait Intercom (études, plans, dossiers, supervision à distance…) ? Ses intervenants
utiliseront-ils l'ERP ? Facture-t-il en euros ou en dinars (devise TND à activer) ?

Si des intervenants d'Intercom accèdent à l'ERP depuis la Tunisie, des données personnelles (salariés, clients)
sont consultées hors Union européenne : prévoir les clauses contractuelles types du RGPD avec Intercom et limiter
leur accès à leur périmètre (règle absolue n° 11).

## 5. Métiers hors télécoms

Bornes électriques, vidéosurveillance et sécurité incendie n'ont pas d'opérateur ni d'outil FMAPP / COS : le
modèle les couvre déjà (opérateur facultatif, BPU par client, sites génériques). Point à confirmer : ces métiers
comportent-ils des **contrats de maintenance** (visites périodiques, facturation récurrente) ? Ce cas n'est pas
prévu au cahier des charges ; il serait à spécifier avant la phase 4.

## 6. Saisie de l'organisation

Une fois les points ci-dessus confirmés : saisie directe dans l'ERP (Configuration > Organisation), ou script de
mise en place versionné. Aucune donnée personnelle (collaborateurs) dans Git : les employés se saisissent dans
l'instance ou s'importent depuis un fichier non versionné.
