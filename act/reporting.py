"""Indicateurs et export Excel du reporting."""
from __future__ import annotations

import io
from datetime import datetime

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .config import Config


def indicateurs(sites: pd.DataFrame, alertes: pd.DataFrame) -> dict:
    actifs = sites[~sites["abandonne"]]
    en_cours = actifs[~actifs["termine"]]
    sites_alerte = set(alertes["site_id"]) if alertes is not None and not alertes.empty else set()
    critiques = (set(alertes.loc[alertes["gravite"] == "critique", "site_id"])
                 if alertes is not None and not alertes.empty else set())
    return {
        "total": len(actifs),
        "en_cours": len(en_cours),
        "termines": int(actifs["termine"].sum()),
        "bloques": int(en_cours["bloque"].sum()),
        "abandonnes": int(sites["abandonne"].sum()),
        "sites_en_alerte": len(sites_alerte),
        "sites_critiques": len(critiques),
        "avancement_moyen": float(actifs["avancement_pct"].mean()) if len(actifs) else 0.0,
        "taux_retard": (len(sites_alerte & set(en_cours["site_id"])) / len(en_cours) * 100) if len(en_cours) else 0.0,
    }


def repartition_etapes(sites: pd.DataFrame, config: Config) -> pd.DataFrame:
    actifs = sites[~sites["abandonne"]]
    lignes = []
    for e in config.workflow.etapes:
        sel = actifs[actifs["etape_code"] == e.code]
        lignes.append({
            "ordre": e.ordre, "etape": e.libelle, "sites": len(sel),
            "bloques": int(sel["bloque"].sum()),
            "hors_delai": int((sel["jours_dans_etape"].astype(float) > (e.sla_jours or float("inf"))).sum()),
            "duree_moyenne_j": round(float(sel["jours_dans_etape"].astype(float).mean()), 1) if len(sel) else None,
            "sla_j": e.sla_jours,
        })
    inconnus = actifs[actifs["etape_code"].isna()]
    if len(inconnus):
        lignes.append({"ordre": 99, "etape": "Non reconnue", "sites": len(inconnus), "bloques": int(inconnus["bloque"].sum()),
                       "hors_delai": 0, "duree_moyenne_j": None, "sla_j": None})
    return pd.DataFrame(lignes)


def synthese_par(sites: pd.DataFrame, alertes: pd.DataFrame, champ: str) -> pd.DataFrame:
    actifs = sites[~sites["abandonne"]].copy()
    actifs[champ] = actifs[champ].fillna("Non renseigné")
    en_alerte = set(alertes["site_id"]) if alertes is not None and not alertes.empty else set()
    actifs["en_alerte"] = actifs["site_id"].isin(en_alerte) & ~actifs["termine"]
    g = actifs.groupby(champ).agg(
        sites=("site_id", "count"), termines=("termine", "sum"), bloques=("bloque", "sum"),
        en_alerte=("en_alerte", "sum"), avancement_moyen=("avancement_pct", "mean"),
    ).reset_index()
    g["avancement_moyen"] = g["avancement_moyen"].round(0)
    return g.sort_values("sites", ascending=False)


_ENTETE = PatternFill("solid", fgColor="1F3A5F")
_COULEURS_PRIO = {"P1": "F8D7DA", "P2": "FFE5B4", "P3": "FFF3CD"}


def _ecrire(writer, df: pd.DataFrame, onglet: str) -> None:
    df = df.copy()
    for c in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[c]):
            df[c] = df[c].dt.date
    df.to_excel(writer, sheet_name=onglet, index=False)
    ws = writer.sheets[onglet]
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = _ENTETE
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    for i, col in enumerate(df.columns, start=1):
        largeur = max([len(str(col))] + [len(str(v)) for v in df[col].head(200).tolist()])
        ws.column_dimensions[get_column_letter(i)].width = min(max(largeur + 2, 10), 60)
    if "priorite" in df.columns:
        idx = list(df.columns).index("priorite") + 1
        for row in ws.iter_rows(min_row=2):
            couleur = _COULEURS_PRIO.get(str(row[idx - 1].value)[:2])
            if couleur:
                for cell in row:
                    cell.fill = PatternFill("solid", fgColor=couleur)


def export_excel(sites: pd.DataFrame, alertes: pd.DataFrame, plan: pd.DataFrame, config: Config,
                 evolution: pd.DataFrame | None = None, source: str = "",
                 extra: dict[str, pd.DataFrame] | None = None) -> bytes:
    kpi = indicateurs(sites, alertes)
    synthese = pd.DataFrame([
        ("Date du rapport", datetime.now().strftime("%d/%m/%Y %H:%M")),
        ("Source", source),
        ("Sites suivis (hors abandons)", kpi["total"]),
        ("Sites en cours", kpi["en_cours"]),
        ("Sites terminés", kpi["termines"]),
        ("Sites bloqués", kpi["bloques"]),
        ("Sites en alerte", kpi["sites_en_alerte"]),
        ("Sites en alerte critique", kpi["sites_critiques"]),
        ("Avancement moyen (%)", round(kpi["avancement_moyen"], 1)),
        ("Part des sites en cours en alerte (%)", round(kpi["taux_retard"], 1)),
    ], columns=["Indicateur", "Valeur"])
    colonnes_sites = ["site_id", "site_nom", "projet", "region", "responsable", "prestataire", "etape_libelle",
                      "statut", "avancement_pct", "date_entree_etape", "jours_dans_etape", "sla_jours",
                      "date_maj", "jours_sans_maj", "date_objectif", "commentaire"]
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        _ecrire(writer, synthese, "Synthèse")
        _ecrire(writer, repartition_etapes(sites, config), "Par étape")
        _ecrire(writer, synthese_par(sites, alertes, "region"), "Par région")
        _ecrire(writer, synthese_par(sites, alertes, "responsable"), "Par responsable")
        if plan is not None and not plan.empty:
            _ecrire(writer, plan.drop(columns=["score"]), "Plan d'actions")
        if alertes is not None and not alertes.empty:
            _ecrire(writer, alertes.assign(gravite=alertes["gravite"].astype(str)), "Alertes")
        if evolution is not None and not evolution.empty:
            _ecrire(writer, evolution[evolution["mouvement"] != "Inchangé"], "Évolution")
        for onglet, df in (extra or {}).items():
            _ecrire(writer, df, onglet[:31])
        _ecrire(writer, sites[[c for c in colonnes_sites if c in sites.columns]], "Sites")
    return buffer.getvalue()
