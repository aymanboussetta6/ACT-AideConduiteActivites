from datetime import date, datetime

import pandas as pd
import pytest

from act import alertes, charger_config, gestion, pointage, reporting
from act.loader import normaliser

REF = datetime(2026, 11, 14)


@pytest.fixture(scope="module")
def cfg():
    return charger_config()


@pytest.fixture(scope="module")
def sites(cfg):
    brut = pd.DataFrame({
        "Code site": ["S1", "S2", "S3", "S4"],
        "Nom site": ["A", "B", "C", "D"],
        "Projet": ["Swap", "Swap", "Upgrade C10", "Swap"],     # Swap : 30 h, 2 400 € ; Upgrade C10 : 40 h
        "Etape workflow": ["VT", "Travaux", "Clôturé", "VT"],
        "Statut": ["En cours", "En cours", "Terminé", "Abandonné"],
        "Date entrée étape": ["01/11/2026", "01/11/2026", "01/10/2026", "01/11/2026"],
        "Date MAJ": ["10/11/2026", "10/11/2026", "01/10/2026", "05/11/2026"],
    })
    return normaliser(brut, cfg, REF)[0]


def journal(lignes):
    return pointage.typer(pd.DataFrame(lignes, columns=["date", "collaborateur", "activite", "site_id", "heures"]))


def test_part_acquise(cfg):
    # VT = 2e étape : RECH (15) terminée + moitié de VT (10) sur un total de 100.
    assert gestion.part_acquise(2, False, cfg) == pytest.approx(0.20)
    assert gestion.part_acquise(1, False, cfg) == pytest.approx(0.075)
    assert gestion.part_acquise(5, True, cfg) == 1.0
    assert gestion.part_acquise(pd.NA, False, cfg) == 0.0


def test_synthese_sites(cfg, sites):
    j = journal([
        ("2026-11-02", "CA Nord", "SUIVI", "S1", 4),       # S1 : 4 h pour 6 h acquises -> dans le budget
        ("2026-11-03", "CA Nord", "SUIVI", "S2", 30),      # S2 : 30 h pour 30 h de budget... à 70 % -> dérive critique
        ("2026-11-03", "BE 1", "ETUDE", "S3", 45),         # S3 terminé : 45 h > 40 h -> budget dépassé
        ("2026-11-04", "Négo 1", "NEGO", "S4", 3),         # S4 abandonné : perte sèche
        ("2026-11-04", "Négo 1", "REUNION", None, 2),
    ])
    jv = gestion.valoriser(j, cfg)
    assert jv.loc[0, "cout"] == 4 * 55 and jv.loc[2, "cout"] == 45 * 60
    assert not bool(jv.loc[4, "imputable"])
    s = gestion.synthese_sites(sites, jv, cfg).set_index("site_id")
    assert s.loc["S1", "heures_acquises"] == 6.0
    assert s.loc["S1", "statut_gestion"] == "Dans le budget"
    assert s.loc["S1", "atterrissage_heures"] == 4 + 24
    # Travaux = 6e étape : 15+10+15+20+10 + 15/2 = 77,5 % de 30 h = 23,25 h acquises.
    assert s.loc["S2", "heures_acquises"] == pytest.approx(23.2, abs=0.1)
    assert s.loc["S2", "statut_gestion"] == "Dérive"
    assert s.loc["S3", "statut_gestion"] == "Budget dépassé"
    assert s.loc["S3", "atterrissage_heures"] == 45
    assert s.loc["S4", "statut_gestion"] == "Abandonné" and s.loc["S4", "prix_vente"] == 0
    assert s.loc["S4", "marge_prevue"] == -3 * 50
    a = gestion.alertes(gestion.synthese_sites(sites, jv, cfg))
    assert set(a["site_id"]) == {"S2"}  # S3 terminé et S4 abandonné : pas d'alerte de pilotage
    kpi = gestion.indicateurs(gestion.synthese_sites(sites, jv, cfg), jv)
    assert kpi["heures_pointees"] == 84 and kpi["heures_internes"] == 2


def test_budget_fichier(cfg, sites):
    fichier = pd.DataFrame({"site_id": ["S1"], "budget_heures": [100.0], "prix_vente": [float("nan")]})
    b = gestion.budgets_sites(sites, cfg, fichier).set_index("site_id")
    assert b.loc["S1", "budget_heures"] == 100 and b.loc["S1", "prix_vente"] == 2400
    assert b.loc["S1", "source_budget"] == "fichier" and b.loc["S2", "source_budget"] == "projet"
    lu = gestion.lire_budgets("Code site;Heures;Prix vente\nS2;12,5;1 000\n".encode(), "b.csv")
    assert lu.iloc[0].tolist() == ["S2", 12.5, 1000.0]


def test_validation(cfg):
    erreurs = pointage.valider(journal([
        ("2026-11-02", "CA Nord", "SUIVI", None, 4),       # activité sur site sans site
        ("2026-11-02", None, "REUNION", None, 1),          # collaborateur manquant
        ("2026-11-02", "CA Nord", "XXX", "S1", 30),        # activité inconnue + heures
        ("2026-11-02", "CA Nord", "REUNION", None, 1),     # OK
    ]), cfg)
    assert len(erreurs) == 4
    assert erreurs[0].startswith("Ligne 1") and "rattachée à un site" in erreurs[0]


def test_journal_persistance(cfg, tmp_path):
    chemin = tmp_path / "pointages.csv"
    j = pointage.ajouter(pointage.journal_vide(), [{"date": date(2026, 11, 2), "collaborateur": "BE 1",
                                                   "activite": "VT", "site_id": "010001", "heures": 1.5}])
    pointage.enregistrer_journal(j, chemin)
    relu = pointage.lire_journal(chemin)
    assert relu.loc[0, "site_id"] == "010001" and relu.loc[0, "heures"] == 1.5
    assert relu.loc[0, "id"] == j.loc[0, "id"] and pd.notna(relu.loc[0, "saisi_le"])
    # Remplacement d'une vue : suppression de la ligne existante, ajout d'une nouvelle.
    edite = pd.DataFrame([{"id": None, "date": date(2026, 11, 3), "collaborateur": "BE 1", "activite": "ETUDE",
                           "site_id": "010001", "heures": 2.0, "commentaire": None, "saisi_le": None}])
    nouveau = pointage.remplacer(relu, set(relu["id"]), edite)
    assert len(nouveau) == 1 and nouveau.loc[0, "activite"] == "ETUDE" and nouveau.loc[0, "id"] != j.loc[0, "id"]


def test_import(cfg):
    csv = ("Date;Salarié;Tâche;Code site;Durée;Commentaire\n"
           "02/11/2026;BE 1;Visite technique;010001;3,5;VT faite\n"
           "03/11/2026;BE 1;réunion interne;;1;\n"
           "04/11/2026;BE 1;Pause café;;1;\n").encode("utf-8")
    lignes, avert = pointage.importer(csv, "temps.csv", cfg)
    assert lignes["activite"].tolist()[:2] == ["VT", "REUNION"]
    assert lignes.loc[0, "heures"] == 3.5 and lignes.loc[0, "date"] == pd.Timestamp("2026-11-02")
    assert any("Pause café" in a for a in avert)
    assert pointage.doublons(lignes.iloc[:1], lignes).tolist() == [True, False, False]


def test_jours_ouvres():
    assert date(2026, 4, 6) in pointage.jours_feries(2026)        # lundi de Pâques 2026
    assert date(2026, 5, 25) in pointage.jours_feries(2026)       # lundi de Pentecôte
    # Semaine du 21/12/2026 : Noël un vendredi -> 4 jours ouvrés.
    assert len(pointage.jours_ouvres(date(2026, 12, 21), date(2026, 12, 27))) == 4


def test_controles(cfg, sites):
    j = journal([
        ("2026-11-02", "CA Nord", "SUIVI", "S1", 7),
        ("2026-11-03", "CA Nord", "SUIVI", "S1", 6),
        ("2026-11-03", "CA Nord", "DEPL", "S1", 5),         # 11 h dans la journée
        ("2026-11-07", "CA Nord", "SUIVI", "S1", 2),        # samedi
        ("2026-11-04", "CA Nord", "SUIVI", "INCONNU", 7),   # site absent de l'extraction
        ("2026-11-05", "CA Nord", "SUIVI", "S3", 7),        # après la clôture de S3 (01/10)
        ("2026-11-06", "CA Nord", "SUIVI", "S4", 7),        # après l'abandon de S4 (05/11)
        ("2026-11-20", "CA Nord", "SUIVI", "S1", 7),        # date future
    ])
    a = pointage.controles(j, sites, cfg, date(2026, 11, 2), date(2026, 11, 30), aujourd_hui=date(2026, 11, 13))
    types = set(a["type"])
    assert {"Journée surchargée", "Jour non ouvré", "Site inconnu", "Site clôturé", "Site abandonné",
            "Date future", "Jours non pointés"} <= types
    saisie = pointage.taux_saisie(j, cfg, date(2026, 11, 2), date(2026, 11, 30), aujourd_hui=date(2026, 11, 13))
    nord = saisie.set_index("collaborateur").loc["CA Nord"]
    # 02/11 → 13/11 : 9 jours ouvrés (11/11 férié) ; pointés les 02, 03, 04, 05, 06.
    assert nord["jours_ouvres"] == 9 and nord["jours_non_pointes"] == 4


def test_exports(cfg, sites):
    jv = gestion.valoriser(journal([("2026-11-02", "CA Nord", "SUIVI", "S1", 4)]), cfg)
    synth = gestion.synthese_sites(sites, jv, cfg)
    onglets = pd.ExcelFile(pd.io.common.BytesIO(gestion.export_excel(synth, jv))).sheet_names
    assert {"Synthèse gestion", "Gestion par site", "Gestion par projet", "Journal des temps"} <= set(onglets)
    a = alertes.detecter(sites, cfg, reference=REF)
    contenu = reporting.export_excel(sites, a, None, cfg, extra=gestion.feuilles(synth, jv))
    assert "Gestion par site" in pd.ExcelFile(pd.io.common.BytesIO(contenu)).sheet_names
    fusion = alertes.fusionner(a, gestion.alertes(synth))
    assert list(fusion["gravite"].cat.categories) == alertes.GRAVITES


def test_perimetre_et_journal_vides(cfg, sites):
    jv_vide = gestion.valoriser(pointage.journal_vide(), cfg)
    s = gestion.synthese_sites(sites, jv_vide, cfg)
    assert set(s["statut_gestion"].astype(str)) <= {"Non démarré", "Terminé", "Abandonné"}
    assert gestion.mensuel(jv_vide).empty and gestion.par_collaborateur(jv_vide).empty
    jv = gestion.valoriser(journal([("2026-11-02", "CA Nord", "SUIVI", "S1", 4)]), cfg)
    s = gestion.synthese_sites(sites.iloc[0:0], jv, cfg)
    assert s.empty and gestion.indicateurs(s, jv)["ecart_pct"] == 0
    gestion.export_excel(s, jv)


def test_stockage_concurrence_et_clotures(tmp_path):
    from act.stockage import JournalTemps, PeriodeCloturee
    # Reprise automatique d'un ancien journal CSV du même dossier.
    pointage.enregistrer_journal(journal([("2026-10-02", "BE 1", "VT", "010001", 2)]), tmp_path / "pointages.csv")
    base = JournalTemps(tmp_path / "pointages.sqlite")
    assert len(base.lire()) == 1
    base.inserer(journal([("2026-11-03", "BE 1", "REUNION", None, 1)]))
    vue_a = base.lire()                                                   # A ouvre le journal...
    base.inserer(journal([("2026-11-04", "CA Nord", "SUIVI", "S1", 3)]))  # ...B saisit pendant ce temps
    edite = vue_a.copy()
    edite.loc[edite["activite"] == "REUNION", "commentaire"] = "Point hebdo"
    edite = edite[edite["activite"] != "VT"]                              # A supprime une ligne
    assert base.appliquer(vue_a, edite) == {"ajoutes": 0, "modifies": 1, "supprimes": 1}
    apres = base.lire()
    assert sorted(apres["activite"]) == ["REUNION", "SUIVI"]              # la saisie de B est préservée
    assert apres.set_index("activite").loc["REUNION", "commentaire"] == "Point hebdo"
    assert base.appliquer(apres, apres) == {"ajoutes": 0, "modifies": 0, "supprimes": 0}

    base.cloturer("2026-11", "CDG")
    with pytest.raises(PeriodeCloturee):
        base.inserer(journal([("2026-11-20", "BE 1", "REUNION", None, 1)]))
    deplace = apres.copy()
    deplace.loc[0, "date"] = pd.Timestamp("2026-12-01")                  # sortir une ligne du mois clôturé
    with pytest.raises(PeriodeCloturee):
        base.appliquer(apres, deplace)
    base.inserer(journal([("2026-12-01", "BE 1", "REUNION", None, 1)]))  # mois ouvert : accepté
    base.rouvrir("2026-11")
    assert base.mois_clotures() == set()


def test_enregistrer_budgets(cfg, sites, tmp_path):
    import copy
    c = copy.deepcopy(cfg)
    c.gestion["budgets"]["fichier"] = str(tmp_path / "budgets.csv")
    gestion.enregistrer_budgets(pd.DataFrame({"site_id": ["S1", "S2"], "budget_heures": [50.0, 60.0],
                                              "prix_vente": [5000.0, float("nan")]}), c)
    gestion.enregistrer_budgets(pd.DataFrame({"site_id": ["S2"], "budget_heures": [65.0], "prix_vente": [1.0]}), c)
    b = gestion.budgets_sites(sites, c).set_index("site_id")
    assert b.loc["S1", "budget_heures"] == 50 and b.loc["S2", "budget_heures"] == 65 and b.loc["S2", "prix_vente"] == 1
    assert b.loc["S3", "source_budget"] == "projet"
