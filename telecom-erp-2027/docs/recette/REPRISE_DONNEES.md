# Reprise des données à la mise en service

Objectif : démarrer l'ERP avec les **données de référence** de PJ Telecom, sans ressaisie et sans intégrer une
seule ligne non contrôlée (règle absolue n° 4).

## Ce qui est repris, ce qui ne l'est pas

| Donnée | Reprise | Comment |
|---|---|---|
| Organisation : directions, agences, centres de coûts | saisie à l'écran (quelques lignes) | Organisation › Agences / Centres de coûts, avant tout import |
| Utilisateurs et autorisations par agence | saisie à l'écran | Paramètres › Utilisateurs, onglet « ERP Télécom » |
| Clients, fournisseurs, sous-traitants, opérateurs | **import** `REPRISE-TIERS` | `tiers.csv` |
| Prestations | **import** `REPRISE-PRESTATIONS` | `prestations.csv` |
| Prix des BPU | **import** `REPRISE-BPU` dans un BPU créé en brouillon, puis activation | `prix_bpu.csv` |
| Collaborateurs (salariés, intérimaires, sous-traitants) | **import** `REPRISE-COLLABORATEURS` | `collaborateurs.csv` |
| Coûts horaires chargés par période | **import** `REPRISE-COUTS` (contrôle de gestion) | `couts_horaires.csv` |
| Sites des affaires | **import** `REPRISE-SITES` | `sites.csv` |
| Affaires en cours, commandes, production déjà réalisée, factures émises, pointages passés | **non repris automatiquement** | **décision D22** ci-dessous |
| Écritures comptables, soldes clients | **jamais** | restent dans le logiciel comptable actuel (cahier des charges) |
| Formats FMAPP, COS, ACT | **non** | connecteurs dédiés, à écrire sur fichiers réels (règle absolue n° 10) |

Les six connecteurs `REPRISE-*` sont créés **en brouillon** à l'installation de `telecom_exchange` (et à sa mise à
jour en 20.0.1.1.0). Leurs fichiers modèles (`addons/telecom/telecom_exchange/data/reprise/`) sont joints à
chaque connecteur comme exemples. Ce sont des **modèles de l'ERP**, pas les formats d'un outil externe.

## Format des fichiers

* CSV, séparateur `;`, encodage UTF-8 (Excel : « CSV UTF-8 (délimité par des points-virgules) »).
* Une ligne d'en-tête **identique** au modèle (mêmes libellés, mêmes accents).
* Nombres à la française acceptés (`180,00`), dates `JJ/MM/AAAA`, booléens `oui` / `non`.
* Codes (tiers, prestations, agences, centres de coûts, sites) mis en majuscules automatiquement.
* Les lignes d'exemple fictives des modèles sont à **supprimer** avant de remplir le fichier.

| Fichier | Colonnes clés (doublons) | Recherche des liens |
|---|---|---|
| `tiers.csv` | `Code` (référence interne du tiers) | Pays par code ISO (FR par défaut) |
| `prestations.csv` | `Code` | Type d'activité par code |
| `prix_bpu.csv` | `BPU` + `Code prestation` | BPU par nom, **uniquement parmi les BPU en brouillon** ; prestation par code |
| `collaborateurs.csv` | `Nom` | Agence et centre de coûts par code ; entreprise d'origine par code tiers |
| `couts_horaires.csv` | `Collaborateur` + `Du` | Collaborateur par nom exact |
| `sites.csv` | `Affaire` + `Code site` | Affaire par numéro (ex. `NGT-2027-0001`) |

Odoo 20 considère un tiers comme une **société** dès qu'il a un numéro de TVA (il n'y a plus de case à cocher) :
renseigner la TVA intracommunautaire des clients et fournisseurs qui en ont une.

Catégories de collaborateur acceptées : `Salarié`, `Intérimaire`, `Sous-traitant` (un intérimaire ou un
sous-traitant doit avoir une entreprise d'origine). Odoo 20 n'a plus de matricule sur la fiche employé : le
coût horaire est rattaché par **nom exact** du collaborateur ; deux homonymes doivent être distingués dans le nom.

## Ordre de reprise (procédure)

Chaque import se fait dans **ERP Télécom › Échanges › Imports › Nouveau**, connecteur `REPRISE-…` :
fichier → **Prévisualiser et contrôler** → corriger le fichier tant qu'il reste des erreurs (rapport d'erreurs
CSV téléchargeable) → **Valider et intégrer**. L'intégration est tout ou rien ; un même fichier ne peut pas être
intégré deux fois ; une ligne déjà importée est ignorée (doublon).

1. **Administrateur fonctionnel** : relire la correspondance des six connecteurs `REPRISE-*` (ERP Télécom ›
   Configuration › Connecteurs) puis **Valider la correspondance**.
2. Saisir directions, agences, centres de coûts, utilisateurs.
3. `tiers.csv` (clients, sous-traitants, opérateurs avec leur code).
4. `prestations.csv`.
5. Créer chaque BPU à l'écran (client, dates de validité) **en brouillon**, puis `prix_bpu.csv`, contrôler les
   prix, **activer** le BPU (il est alors figé).
6. `collaborateurs.csv`.
7. `couts_horaires.csv` (contrôle de gestion : données sensibles).
8. Créer les affaires reprises (voir D22), puis `sites.csv`.
9. Contrôle de reprise : nombres de lignes importées par lot (Échanges › Imports) comparés aux fichiers sources,
   contrôle par sondage de 10 fiches par fichier, signé par le responsable de chaque donnée.
10. Les connecteurs de reprise sont ensuite **archivés** (le journal des échanges reste consultable).

Le test automatisé `test_telecom_acceptance/tests/test_reprise.py` déroule cette procédure sur les modèles
fictifs (à chaque exécution de `scripts/run_tests.sh`).

## Décision D22 – affaires en cours à la date de bascule

À décider par la direction (le cahier des charges ne le prévoit pas). Options :

| Option | Principe | Avantages | Limites |
|---|---|---|---|
| A. **Démarrage à zéro** (recommandée) | Seules les nouvelles affaires sont créées dans l'ERP ; les affaires en cours se terminent dans les outils actuels | aucune donnée incomplète ; marges justes dès le départ | deux outils pendant la fin des affaires en cours |
| B. Reprise des affaires en cours avec leur **reste à faire** | Chaque affaire est créée avec sa commande (montant restant), son budget restant ; la production et les coûts antérieurs restent dans les outils actuels | un seul outil rapidement | marge partielle : l'ERP affiche la limite « données antérieures non reprises » (règle absolue n° 7) |
| C. Reprise complète de l'historique | Commandes, productions acceptées, factures, coûts passés | historique complet | long, risqué, demande des fichiers sources fiables pour chaque type de donnée ; déconseillé |

Quelle que soit l'option, la **date de bascule** est la même pour la production, le pointage et la facturation :
aucune production ne doit être facturée à la fois dans l'ancien outil et dans l'ERP (règle absolue n° 6).

## Données personnelles (RGPD)

* Reprendre uniquement ce qui est utile : nom, agence, fonction, courriel professionnel ; **pas** d'adresse
  personnelle, de numéro de sécurité sociale, de salaire individuel (le coût horaire chargé suffit).
* Les fichiers de reprise contiennent des données réelles : ils ne vont **jamais** dans le dépôt Git ; les
  transmettre par un moyen interne, puis les supprimer après le contrôle de reprise (une copie reste archivée
  dans le lot d'import, visible du contrôle de gestion et de l'administrateur seulement).
* Coûts horaires : import et lecture réservés au contrôle de gestion et à la direction.
