"""Détection des alertes et blocages."""
from __future__ import annotations

import pandas as pd

from .config import Config

GRAVITES = ["critique", "haute", "moyenne", "basse"]
COLONNES = ["site_id", "site_nom", "region", "responsable", "etape_libelle",
            "type", "gravite", "message", "valeur"]


def _ligne(site: pd.Series, type_: str, gravite: str, message: str, valeur=None) -> dict:
    return {
        "site_id": site["site_id"], "site_nom": site.get("site_nom"), "region": site.get("region"),
        "responsable": site.get("responsable"), "etape_libelle": site.get("etape_libelle"),
        "type": type_, "gravite": gravite, "message": message, "valeur": valeur,
    }


def detecter(sites: pd.DataFrame, config: Config, precedent: pd.DataFrame | None = None,
             reference: pd.Timestamp | None = None) -> pd.DataFrame:
    regles = (config.regles.get("alertes") or {})
    reference = pd.Timestamp(reference or pd.Timestamp.now()).normalize()
    actifs = sites[~sites["termine"] & ~sites["abandonne"]]
    lignes: list[dict] = []

    r = regles.get("statut_bloquant", {})
    if r.get("actif", True):
        for _, s in actifs[actifs["bloque"]].iterrows():
            lignes.append(_ligne(s, "Blocage", "critique", f"Statut bloquant : {s['statut']}", s["statut"]))

    r = regles.get("depassement_sla", {})
    if r.get("actif", True):
        mult = float(r.get("multiplicateur_critique", 1.5))
        mask = actifs["sla_jours"].notna() & actifs["jours_dans_etape"].notna() & (
            actifs["jours_dans_etape"].astype(float) > actifs["sla_jours"])
        for _, s in actifs[mask].iterrows():
            jours, sla = int(s["jours_dans_etape"]), s["sla_jours"]
            gravite = "critique" if jours > sla * mult else "haute"
            lignes.append(_ligne(s, "Retard étape", gravite,
                                 f"{jours} j dans « {s['etape_libelle']} » (cible {sla:g} j, +{jours - sla:g} j)",
                                 jours - sla))

    r = regles.get("sans_mise_a_jour", {})
    if r.get("actif", True):
        seuil = int(r.get("jours", 21))
        mask = actifs["jours_sans_maj"].notna() & (actifs["jours_sans_maj"] > seuil)
        for _, s in actifs[mask].iterrows():
            lignes.append(_ligne(s, "Sans mise à jour", "moyenne",
                                 f"Aucune mise à jour depuis {int(s['jours_sans_maj'])} j (seuil {seuil} j)",
                                 int(s["jours_sans_maj"])))

    r = regles.get("date_objectif_depassee", {})
    if r.get("actif", True):
        mask = actifs["date_objectif"].notna() & (actifs["date_objectif"] < reference)
        for _, s in actifs[mask].iterrows():
            retard = (reference - s["date_objectif"]).days
            lignes.append(_ligne(s, "Objectif dépassé", "haute",
                                 f"Date objectif {s['date_objectif']:%d/%m/%Y} dépassée de {retard} j", retard))

    r = regles.get("donnee_manquante", {})
    if r.get("actif", True):
        for _, s in sites[sites["etape_code"].isna() & ~sites["abandonne"]].iterrows():
            lignes.append(_ligne(s, "Donnée manquante", "moyenne",
                                 f"Étape non reconnue : « {s['etape'] if pd.notna(s['etape']) else 'vide'} »"))
        mask = actifs["etape_code"].notna() & actifs["date_entree_etape"].isna()
        for _, s in actifs[mask].iterrows():
            lignes.append(_ligne(s, "Donnée manquante", "basse", "Date d'entrée dans l'étape absente"))

    r = regles.get("recul_workflow", {})
    if r.get("actif", True) and precedent is not None and not precedent.empty:
        avant = precedent.assign(site_id=precedent["site_id"].astype(str)).set_index("site_id")["etape_ordre"]
        for _, s in sites.iterrows():
            o_avant = avant.get(str(s["site_id"]))
            if pd.notna(o_avant) and pd.notna(s["etape_ordre"]) and s["etape_ordre"] < o_avant:
                etape_avant = config.workflow.etapes[int(o_avant) - 1].libelle
                lignes.append(_ligne(s, "Recul workflow", "haute",
                                     f"Retour de « {etape_avant} » à « {s['etape_libelle']} »"))

    df = pd.DataFrame(lignes, columns=COLONNES)
    if df.empty:
        return df
    df["gravite"] = pd.Categorical(df["gravite"], categories=GRAVITES, ordered=True)
    return df.sort_values(["gravite", "valeur"], ascending=[True, False], na_position="last").reset_index(drop=True)


def fusionner(*tables: pd.DataFrame | None) -> pd.DataFrame:
    """Réunit plusieurs tables d'alertes (ex. alertes workflow + dérives budget) et les retrie."""
    tables = [t for t in tables if t is not None and not t.empty]
    if not tables:
        df = pd.DataFrame(columns=COLONNES)
        df["gravite"] = pd.Categorical([], categories=GRAVITES, ordered=True)
        return df
    df = pd.concat([t[COLONNES].assign(gravite=t["gravite"].astype(str)) for t in tables], ignore_index=True)
    df["gravite"] = pd.Categorical(df["gravite"], categories=GRAVITES, ordered=True)
    return df.sort_values("gravite", kind="stable").reset_index(drop=True)
