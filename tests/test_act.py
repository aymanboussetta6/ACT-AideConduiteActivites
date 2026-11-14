from datetime import datetime

import pandas as pd
import pytest

from act import charger, charger_config
from act import actions, alertes, historique, reporting
from act.loader import normaliser

REF = datetime(2026, 11, 14)


@pytest.fixture(scope="module")
def cfg():
    return charger_config()


def extraction_test() -> pd.DataFrame:
    return pd.DataFrame({
        "Code site": ["010001", "690002", "750003", "130004", "380005"],
        "Nom site": ["A", "B", "C", "D", "E"],
        "Région": ["ARA", "ARA", "IDF", "PACA", "ARA"],
        "Chargé d'affaires": ["CA1", "CA1", "CA2", None, "CA2"],
        "Etape workflow": ["VT", "Travaux", "Clôturé", "Inconnue", "bail"],
        "Statut": ["En cours", "Bloqué", "Terminé", "En cours", "En cours"],
        "Date entrée étape": ["01/11/2026", "01/09/2026", "01/01/2026", None, "20/10/2026"],
        "Date MAJ": ["10/11/2026", "01/09/2026", "01/01/2026", "13/11/2026", "13/11/2026"],
        "Date objectif": [None, "01/10/2026", None, None, None],
    })


def test_normalisation(cfg):
    sites, trouvees, manquantes, avert = normaliser(extraction_test(), cfg, REF)
    assert trouvees["site_id"] == "Code site"
    assert sites["site_id"].tolist()[0] == "010001"
    assert sites["etape_code"].tolist()[:3] == ["VT", "TRAV", "CLOS"]
    assert sites.loc[4, "etape_code"] == "BAIL"  # alias insensible à la casse
    assert pd.isna(sites.loc[3, "etape_code"])
    assert sites.loc[0, "jours_dans_etape"] == 13
    assert bool(sites.loc[1, "bloque"]) and bool(sites.loc[2, "termine"])
    assert sites.loc[2, "avancement_pct"] == 100
    assert any("Inconnue" in a for a in avert)


def test_alertes(cfg):
    sites, *_ = normaliser(extraction_test(), cfg, REF)
    a = alertes.detecter(sites, cfg, reference=REF)
    b = a[a["site_id"] == "690002"]
    assert set(b["type"]) >= {"Blocage", "Retard étape", "Sans mise à jour", "Objectif dépassé"}
    assert "Donnée manquante" in set(a.loc[a["site_id"] == "130004", "type"])
    assert "750003" not in set(a["site_id"])  # site terminé : pas d'alerte
    assert "010001" not in set(a["site_id"])  # dans les délais


def test_plan_actions(cfg):
    sites, *_ = normaliser(extraction_test(), cfg, REF)
    a = alertes.detecter(sites, cfg, reference=REF)
    plan = actions.construire_plan(sites, a, cfg, reference=REF)
    assert plan.iloc[0]["site_id"] == "690002"
    assert plan.iloc[0]["priorite"].startswith("P1")
    assert "750003" not in set(plan["site_id"])
    assert plan.set_index("site_id").loc["010001", "action"].startswith("Planifier")


def test_mode_jalons(cfg):
    cfg.mapping["mode"] = "jalons"
    try:
        brut = pd.DataFrame({
            "Code site": ["S1", "S2", "S3"],
            "Date EB": ["01/09/2026", "01/09/2026", "01/01/2026"],
            "Date VT": ["10/09/2026", None, "01/02/2026"],
            "Date APD validé": [None, None, "01/03/2026"],
            "Date clôture": [None, None, "01/10/2026"],
        })
        sites, *_ = normaliser(brut, cfg, REF)
        assert sites["etape_code"].tolist() == ["CONC", "VT", "CLOS"]
        assert sites.loc[0, "date_entree_etape"] == pd.Timestamp("2026-09-10")
    finally:
        cfg.mapping["mode"] = "etape_courante"


def test_historique_et_recul(cfg, tmp_path):
    sites, *_ = normaliser(extraction_test(), cfg, REF)
    assert historique.enregistrer_photo(sites, "aaa", tmp_path) is not None
    assert historique.enregistrer_photo(sites, "aaa", tmp_path) is None  # dédoublonnage
    brut2 = extraction_test()
    brut2.loc[1, "Etape workflow"] = "Conception"  # recul Travaux -> Conception
    brut2.loc[0, "Etape workflow"] = "Conception"  # avance VT -> Conception
    sites2, *_ = normaliser(brut2, cfg, REF)
    prec = historique.photo_precedente(tmp_path, "bbb")
    evo = historique.comparer(sites2, prec).set_index("site_id")
    assert evo.loc["690002", "mouvement"] == "Recul"
    assert evo.loc["010001", "mouvement"] == "Avancé"
    a = alertes.detecter(sites2, cfg, prec, reference=REF)
    assert "Recul workflow" in set(a["type"])


def test_export_excel_et_csv(cfg, tmp_path):
    chemin = tmp_path / "extract.csv"
    extraction_test().to_csv(chemin, sep=";", index=False, encoding="utf-8-sig")
    ext = charger(chemin, cfg)
    assert ext.sites["site_id"].iloc[0] == "010001"
    a = alertes.detecter(ext.sites, cfg)
    plan = actions.construire_plan(ext.sites, a, cfg)
    contenu = reporting.export_excel(ext.sites, a, plan, cfg)
    onglets = pd.ExcelFile(pd.io.common.BytesIO(contenu)).sheet_names
    assert {"Synthèse", "Par étape", "Plan d'actions", "Alertes", "Sites"} <= set(onglets)
