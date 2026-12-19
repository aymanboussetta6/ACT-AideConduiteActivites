# ACT - Aide à la Conduite d'activités

Application web qui se branche sur l'**extraction de la base Fmapp** (Free Mobile) pour piloter
l'avancement des chantiers site par site, selon le workflow de déploiement.

| Onglet | Contenu |
|---|---|
| 📊 Tableau de bord | Indicateurs clés, sites par étape (dans les délais / hors délai / bloqués), durée moyenne vs SLA, avancement par région |
| 🚨 Alertes | Blocages, dépassements de SLA, sites sans mise à jour, dates objectif dépassées, reculs dans le workflow, données manquantes |
| ✅ Plan d'actions | Pour chaque site en cours : prochaine action, porteur, échéance, priorité P1→P4 et motifs ; export CSV |
| 📈 Évolution | Comparaison avec une photo précédente de l'extraction : sites avancés, en recul, nouveaux, disparus |
| ⏱️ Pointage | Saisie des temps par collaborateur, site et activité ; journal modifiable ; import d'un export de temps ; contrôles (jours non pointés, journées surchargées, sites inconnus ou clôturés…) ; clôture mensuelle |
| 💶 Contrôle de gestion | Budget vs réalisé par site, valeur acquise, écart, atterrissage, marge prévue ; synthèses par projet/région/responsable ; budgets site par site importables ; export Excel |
| 📄 Reporting | Rapport Excel multi-onglets prêt à diffuser (synthèse, par étape/région/responsable, alertes, plan d'actions, évolution) |
| 🔎 Sites | Recherche et liste détaillée |

## Démarrage

```bash
pip install -r requirements.txt
streamlit run app.py
```

Puis ouvrir http://localhost:8501. Une extraction **fictive** est fournie
(`data/exemple/extraction_fmapp_exemple.xlsx`, régénérable avec `python scripts/generer_exemple.py`).

## Brancher l'extraction réelle Fmapp

1. **Source** : dans `config/mapping.yaml`, renseigner `source.chemin` avec l'emplacement où l'export Fmapp
   est déposé (dossier partagé, OneDrive/SharePoint synchronisé…). En mode « Fichier surveillé », l'application
   vérifie le fichier toutes les 30 s (`config/regles.yaml`) et se recharge dès qu'il change.
   Le mode « Import manuel » permet aussi de glisser-déposer un fichier.
2. **Colonnes** : dans `config/mapping.yaml > colonnes`, indiquer pour chaque champ le ou les intitulés de colonne
   de l'extraction (casse, accents et espaces ignorés). Le panneau « Contrôle des colonnes » montre ce qui a été trouvé.
3. **Workflow** : dans `config/workflow.yaml`, décrire les étapes réelles dans l'ordre, avec leurs `alias`
   (valeurs telles qu'elles apparaissent dans Fmapp), le SLA en jours, le porteur et l'action suivante.
   Le workflow fourni est un **exemple type** à remplacer.
4. **Mode de lecture** (`mapping.yaml > mode`) :
   - `etape_courante` : l'extraction a une colonne « étape » ;
   - `jalons` : l'extraction a une colonne de date par jalon ; l'étape courante est déduite du jalon daté
     le plus avancé (renseigner `colonne_date` dans chaque étape).
5. **Alertes** : seuils et règles dans `config/regles.yaml`, statuts bloquants/abandon dans `mapping.yaml`.

Les étapes non reconnues sont signalées en haut de page pour compléter les alias.

## Pointage et contrôle de gestion

Tout se règle dans `config/gestion.yaml` (valeurs fournies = **exemple fictif** à remplacer) :

- **collaborateurs** et **profils** : coût horaire chargé par profil (ou `taux_horaire` individuel) ;
- **activités** : `imputable: true` pour le temps passé sur un site (site obligatoire), `false` pour le temps interne ;
- **budgets** : heures et prix de vente par site selon le **projet** ; `repartition_etapes` donne la part du budget
  consommée par chaque étape. Des budgets **site par site** se chargent depuis l'onglet Contrôle de gestion
  (« Budgets site par site » : télécharger le modèle, l'ajuster, le réimporter) ; ils sont conservés dans
  `budgets.fichier` (CSV `site_id;heures;prix_vente`) ;
- **seuils** de dérive.

Le journal des temps est une base **SQLite** (`data/pointage/pointages.sqlite`, non versionnée) : un simple fichier,
sans serveur à installer. Chaque enregistrement n'écrit que les lignes ajoutées, modifiées ou supprimées, dans une
transaction : plusieurs personnes peuvent saisir en même temps (base placée sur un partage réseau, via `pointage.fichier`)
sans écraser le travail des autres. Un ancien journal `pointages.csv` posé dans le même dossier est repris
automatiquement à la création de la base.
Tant que la base est vide, un bouton charge des pointages **fictifs** (`data/exemple/pointages_exemple.csv`,
régénérable avec `python scripts/generer_pointages_exemple.py`).

**Clôture mensuelle** (sous-onglet 🔒 Clôture) : une fois les contrôles d'un mois corrigés, on le clôture ; plus aucun
pointage de ce mois ne peut alors être ajouté, modifié, supprimé ou importé, jusqu'à sa réouverture. Seul un mois
terminé peut être clôturé ; le tableau indique pour chaque mois ouvert le nombre d'anomalies restantes.
L'import accepte un xlsx/csv avec au minimum les colonnes date, collaborateur et heures (activité, code site
et commentaire facultatifs ; intitulés reconnus sans tenir compte de la casse ni des accents).

Méthode de calcul, volontairement simple :

| Indicateur | Calcul |
|---|---|
| Coût réalisé | heures × taux horaire du collaborateur |
| Valeur acquise | budget × (parts des étapes terminées + moitié de l'étape en cours) |
| Écart | réalisé - valeur acquise (positif = plus d'heures que l'avancement ne le justifie) |
| Atterrissage | réalisé + budget restant à acquérir |
| Marge prévue | prix de vente - coût à l'atterrissage (un site abandonné n'est pas facturé) |
| Statut | Budget dépassé (réalisé > budget), Dérive critique / Dérive (écart > seuils), Dans le budget… |

Les sites en dérive remontent dans les **alertes** et le **plan d'actions** (désactivable dans le panneau latéral),
et les onglets de gestion sont ajoutés au rapport Excel principal.

Limite : si deux personnes modifient **la même ligne** du journal en même temps, la dernière enregistrée l'emporte.
Il n'y a pas de gestion des droits : tout utilisateur de l'appli peut clôturer ou rouvrir un mois.

## Intégration Odoo (PJ Telecom)

L'ERP lui-même (Odoo 19 Community auto-hébergé : ventes, achats, facturation, feuilles de temps, API) s'installe avec
le kit du dossier [`erp-odoo/`](erp-odoo/README.md).

Mode « **Odoo saisit, ACT pilote** » : les temps sont saisis dans les **feuilles de temps d'Odoo** (appli mobile,
validation, droits d'Odoo) ; ACT les relit pour les contrôles, la dérive budget, les alertes et le reporting.
Le journal interne d'ACT (onglet Pointage) n'est alors plus utilisé.

| Odoo | ACT |
|---|---|
| Ligne de feuille de temps (`account.analytic.line` rattachée à un projet) | Pointage |
| Projet (ou tâche) dont le nom commence par le code site, ex. « 750012 - SITE_75_0012 » | Site Fmapp |
| Nom de la tâche, puis description de la ligne (mots-clés) | Activité |
| Coût calculé par Odoo sur la ligne (coût horaire de l'employé) | Coût réalisé |
| Projets listés dans `projets_internes` (Interne, congés…) | Temps interne |

Mise en route :

1. Dans Odoo, créer un utilisateur dédié (lecture sur Projet, Feuilles de temps, Employés) et une **clé API**
   (Préférences > Sécurité du compte).
2. Renseigner `url`, `base` (et `utilisateur` pour Odoo ≤ 18) dans `config/odoo.yaml`. La clé ne va **jamais**
   dans ce fichier : variable d'environnement `ODOO_CLE_API`, ou `.streamlit/secrets.toml` (`[odoo]` `cle_api = "..."`).
3. Vérifier la lecture : `python scripts/tester_odoo.py` (lecture seule) montre les codes site reconnus,
   les activités déduites et les projets sans site ; ajuster `sites.motif`, `projets_internes` et `activites.mots_cles`.
4. Passer `actif: true`. Le panneau latéral indique la source des temps ; « Relire Odoo » force une relecture
   (sinon toutes les `cache_minutes`).

Protocole : XML-RPC pour Odoo ≤ 18, API JSON-2 pour Odoo ≥ 19 (XML-RPC y est déprécié et sera retiré en 22) ;
`protocole: auto` choisit selon la version du serveur.
L'onglet Pointage affiche alors les contrôles, les temps lus et un **rapprochement sites / projets** (sites en cours
sans projet Odoo, projets dont le code ne correspond à aucun site). Si `creation_projets.actif` vaut `true`, ACT peut
y créer les projets manquants, après confirmation : c'est la seule écriture dans Odoo.

## Historique

À chaque nouvelle version de l'extraction (contenu différent), une photo est enregistrée dans
`data/historique/`. Elle sert à l'onglet Évolution et à l'alerte « Recul workflow ».
Ce dossier n'est pas versionné.

## Structure

```
app.py               Interface Streamlit
act/config.py        Lecture de la configuration
act/loader.py        Lecture et normalisation de l'extraction (xlsx/csv, mode étape ou jalons)
act/alertes.py       Règles d'alerte
act/actions.py       Plan d'actions priorisé
act/historique.py    Photos et comparaison
act/reporting.py     Indicateurs et export Excel
act/pointage.py      Journal des temps, import, contrôles de saisie, jours ouvrés
act/stockage.py      Base SQLite du journal et clôtures mensuelles
act/odoo.py          Connecteur Odoo (XML-RPC / JSON-2) : temps, employés, projets
act/gestion.py       Valorisation, budget vs réalisé, valeur acquise, atterrissage, marge
ui_gestion.py        Onglets Pointage et Contrôle de gestion
config/              mapping.yaml, workflow.yaml, regles.yaml, gestion.yaml, odoo.yaml
scripts/             Données d'exemple, diagnostic Odoo
tests/               Tests (pytest, dont un faux serveur Odoo)
```
