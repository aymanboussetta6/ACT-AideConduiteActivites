# ACT - Aide à la Conduite d'activités

Application web qui se branche sur l'**extraction de la base Fmapp** (Free Mobile) pour piloter
l'avancement des chantiers site par site, selon le workflow de déploiement.

| Onglet | Contenu |
|---|---|
| 📊 Tableau de bord | Indicateurs clés, sites par étape (dans les délais / hors délai / bloqués), durée moyenne vs SLA, avancement par région |
| 🚨 Alertes | Blocages, dépassements de SLA, sites sans mise à jour, dates objectif dépassées, reculs dans le workflow, données manquantes |
| ✅ Plan d'actions | Pour chaque site en cours : prochaine action, porteur, échéance, priorité P1→P4 et motifs ; export CSV |
| 📈 Évolution | Comparaison avec une photo précédente de l'extraction : sites avancés, en recul, nouveaux, disparus |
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
config/              mapping.yaml, workflow.yaml, regles.yaml
tests/               Tests (pytest)
```
