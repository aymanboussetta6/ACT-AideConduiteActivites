"""Photos successives de l'extraction, pour suivre l'évolution dans le temps."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd

COLONNES_PHOTO = ["site_id", "site_nom", "region", "responsable", "etape_code", "etape_ordre", "statut", "date_maj"]


def lister_photos(dossier: Path) -> list[Path]:
    if not dossier.exists():
        return []
    return sorted(dossier.glob("photo_*.csv"))


def date_photo(chemin: Path) -> datetime:
    _, jour, heure, *_ = chemin.stem.split("_")
    return datetime.strptime(jour + heure, "%Y%m%d%H%M%S")


def enregistrer_photo(sites: pd.DataFrame, empreinte: str, dossier: Path,
                      horodatage: datetime | None = None) -> Path | None:
    """Enregistre une photo si ce contenu n'a pas déjà été photographié. Retourne le chemin créé."""
    dossier.mkdir(parents=True, exist_ok=True)
    if any(p.stem.endswith(empreinte) for p in lister_photos(dossier)):
        return None
    horodatage = horodatage or datetime.now()
    chemin = dossier / f"photo_{horodatage:%Y%m%d_%H%M%S}_{empreinte}.csv"
    cols = [c for c in COLONNES_PHOTO if c in sites.columns]
    sites[cols].to_csv(chemin, index=False, sep=";", encoding="utf-8-sig")
    return chemin


def lire_photo(chemin: Path) -> pd.DataFrame:
    df = pd.read_csv(chemin, sep=";", encoding="utf-8-sig", dtype={"site_id": str})
    df["etape_ordre"] = pd.to_numeric(df.get("etape_ordre"), errors="coerce").astype("Int64")
    return df


def photo_precedente(dossier: Path, empreinte_actuelle: str) -> pd.DataFrame | None:
    """Dernière photo dont le contenu diffère de l'extraction actuelle."""
    photos = [p for p in lister_photos(dossier) if not p.stem.endswith(empreinte_actuelle)]
    return lire_photo(photos[-1]) if photos else None


def comparer(actuel: pd.DataFrame, precedent: pd.DataFrame) -> pd.DataFrame:
    """Compare deux états et qualifie le mouvement de chaque site."""
    a = actuel[["site_id", "site_nom", "region", "responsable", "etape_code", "etape_ordre", "etape_libelle", "statut"]].copy()
    p = precedent[["site_id", "etape_code", "etape_ordre", "statut"]].copy()
    p["site_id"] = p["site_id"].astype(str)
    a["site_id"] = a["site_id"].astype(str)
    fusion = a.merge(p, on="site_id", how="outer", suffixes=("", "_avant"), indicator=True)

    def mouvement(ligne) -> str:
        if ligne["_merge"] == "left_only":
            return "Nouveau"
        if ligne["_merge"] == "right_only":
            return "Disparu"
        avant, apres = ligne["etape_ordre_avant"], ligne["etape_ordre"]
        if pd.notna(avant) and pd.notna(apres):
            if apres > avant:
                return "Avancé"
            if apres < avant:
                return "Recul"
        if str(ligne["statut"]) != str(ligne["statut_avant"]):
            return "Statut modifié"
        return "Inchangé"

    fusion["mouvement"] = fusion.apply(mouvement, axis=1)
    fusion["etapes_gagnees"] = (fusion["etape_ordre"].astype("Float64") - fusion["etape_ordre_avant"].astype("Float64"))
    return fusion.drop(columns="_merge")
