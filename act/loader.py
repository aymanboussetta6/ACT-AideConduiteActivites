"""Lecture de l'extraction Fmapp et normalisation vers le modèle ACT."""
from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, BinaryIO

import pandas as pd

from .config import Config, normaliser_texte

CHAMPS_DATES = ["date_entree_etape", "date_maj", "date_objectif"]
CHAMPS_TEXTE = [
    "site_id", "site_nom", "projet", "region", "departement",
    "responsable", "prestataire", "etape", "statut", "commentaire",
]


@dataclass
class Extraction:
    """Résultat du chargement : données normalisées et métadonnées."""

    sites: pd.DataFrame
    brut: pd.DataFrame
    colonnes_trouvees: dict[str, str]
    colonnes_manquantes: list[str]
    empreinte: str
    source: str
    date_chargement: datetime = field(default_factory=datetime.now)
    avertissements: list[str] = field(default_factory=list)


def lire_fichier(contenu: bytes, nom: str, config: Config) -> pd.DataFrame:
    """Lit un fichier xlsx/xls/csv depuis ses octets."""
    src = config.source
    suffixe = Path(nom).suffix.lower()
    entete = src.get("ligne_entete", 0)
    if suffixe in (".csv", ".txt"):
        sep = src.get("separateur_csv", ";")
        enc = src.get("encodage_csv", "utf-8-sig")
        try:
            return pd.read_csv(io.BytesIO(contenu), sep=sep, encoding=enc, header=entete, dtype=str)
        except UnicodeDecodeError:
            return pd.read_csv(io.BytesIO(contenu), sep=sep, encoding="latin-1", header=entete, dtype=str)
    if suffixe in (".xlsx", ".xlsm", ".xls"):
        # dtype=object : conserve les codes site tels quels (zéros en tête).
        return pd.read_excel(io.BytesIO(contenu), sheet_name=src.get("onglet", 0), header=entete, dtype=object)
    raise ValueError(f"Format non pris en charge : {suffixe} (attendu : xlsx, xls, csv)")


def trouver_colonne(colonnes: list[str], candidats: Any) -> str | None:
    if candidats is None:
        return None
    if isinstance(candidats, str):
        candidats = [candidats]
    index = {normaliser_texte(c): c for c in colonnes}
    for cand in candidats:
        trouve = index.get(normaliser_texte(cand))
        if trouve is not None:
            return trouve
    return None


def convertir_dates(serie: pd.Series) -> pd.Series:
    if pd.api.types.is_datetime64_any_dtype(serie):
        return serie.dt.tz_localize(None) if serie.dt.tz is not None else serie
    if serie.map(lambda v: isinstance(v, (datetime, pd.Timestamp)) or pd.isna(v)).all():
        return pd.to_datetime(serie, errors="coerce")
    # Numéros de série Excel (ex. 45678) éventuellement présents dans un CSV.
    numerique = pd.to_numeric(serie, errors="coerce")
    if numerique.notna().sum() > 0 and numerique.notna().sum() == serie.notna().sum():
        return pd.to_datetime(numerique, unit="D", origin="1899-12-30", errors="coerce")
    return pd.to_datetime(serie, errors="coerce", dayfirst=True)


def _texte(serie: pd.Series) -> pd.Series:
    return serie.astype("string").str.strip().replace({"": pd.NA, "nan": pd.NA, "None": pd.NA})


def normaliser(brut: pd.DataFrame, config: Config, reference: datetime | None = None) -> tuple[pd.DataFrame, dict, list, list]:
    """Transforme l'extraction brute en table « sites » au format ACT."""
    reference = pd.Timestamp(reference or datetime.now()).normalize()
    brut = brut.dropna(how="all").copy()
    brut.columns = [str(c).strip() for c in brut.columns]
    colonnes = list(brut.columns)
    avertissements: list[str] = []

    trouvees: dict[str, str] = {}
    for champ, candidats in config.colonnes.items():
        col = trouver_colonne(colonnes, candidats)
        if col is not None:
            trouvees[champ] = col
    manquantes = [c for c in config.colonnes if c not in trouvees]

    df = pd.DataFrame(index=brut.index)
    for champ in CHAMPS_TEXTE:
        df[champ] = _texte(brut[trouvees[champ]]) if champ in trouvees else pd.Series(pd.NA, index=brut.index, dtype="string")
    for champ in CHAMPS_DATES:
        df[champ] = convertir_dates(brut[trouvees[champ]]) if champ in trouvees else pd.NaT

    if "site_id" not in trouvees:
        avertissements.append("Colonne identifiant site introuvable : numérotation automatique utilisée.")
        df["site_id"] = [f"SITE-{i + 1:05d}" for i in range(len(df))]
    df["site_id"] = df["site_id"].fillna(pd.Series([f"SANS-ID-{i + 1}" for i in range(len(df))], index=df.index))

    wf = config.workflow
    if config.mode == "jalons":
        df = _etape_depuis_jalons(df, brut, config, avertissements)
    else:
        if "etape" not in trouvees:
            avertissements.append("Colonne « étape » introuvable : vérifiez config/mapping.yaml ou passez en mode « jalons ».")
        etapes = df["etape"].map(lambda v: wf.trouver(v))
        df["etape_code"] = etapes.map(lambda e: e.code if e else pd.NA).astype("string")

    etapes = df["etape_code"].map(lambda c: wf.par_code(c) if pd.notna(c) else None)
    df["etape_ordre"] = etapes.map(lambda e: e.ordre if e else pd.NA).astype("Int64")
    df["etape_libelle"] = etapes.map(lambda e: e.libelle if e else pd.NA).astype("string")
    df["sla_jours"] = etapes.map(lambda e: e.sla_jours if e and e.sla_jours is not None else float("nan")).astype(float)
    df["termine"] = etapes.map(lambda e: bool(e and e.ordre >= wf.ordre_final))
    df["avancement_pct"] = (
        (df["etape_ordre"].astype(float) - 1) / max(wf.ordre_final - 1, 1) * 100
    ).clip(0, 100).round(0)

    statut_norm = df["statut"].map(normaliser_texte)
    df["bloque"] = statut_norm.isin(config.statuts_bloquants)
    df["abandonne"] = statut_norm.isin(config.statuts_abandon)

    df["jours_dans_etape"] = (reference - df["date_entree_etape"]).dt.days.astype("Int64")
    df["jours_sans_maj"] = (reference - df["date_maj"]).dt.days.astype("Int64")
    df["date_echeance_etape"] = df["date_entree_etape"] + pd.to_timedelta(df["sla_jours"], unit="D")

    inconnues = df.loc[df["etape_code"].isna() & df["etape"].notna(), "etape"].unique().tolist()
    if inconnues:
        avertissements.append(
            "Étapes non reconnues (à ajouter en alias dans config/workflow.yaml) : "
            + ", ".join(map(str, inconnues[:15]))
        )
    doublons = df["site_id"].duplicated().sum()
    if doublons:
        avertissements.append(f"{doublons} ligne(s) avec un identifiant site en doublon.")

    return df.reset_index(drop=True), trouvees, manquantes, avertissements


def _etape_depuis_jalons(df: pd.DataFrame, brut: pd.DataFrame, config: Config, avert: list[str]) -> pd.DataFrame:
    """Mode jalons : l'étape courante est la première étape dont le jalon n'est pas daté."""
    wf = config.workflow
    colonnes = list(brut.columns)
    dates: dict[str, pd.Series] = {}
    for etape in wf.etapes:
        col = trouver_colonne(colonnes, etape.colonne_date)
        if col is None:
            if etape.colonne_date:
                avert.append(f"Jalon « {etape.colonne_date} » ({etape.libelle}) introuvable dans l'extraction.")
            continue
        dates[etape.code] = convertir_dates(brut[col])

    # L'étape courante suit le jalon daté le plus avancé (les jalons absents de
    # l'extraction sont ignorés) ; un jalon final daté clôt le site.
    codes, entrees = [], []
    for idx in df.index:
        dernier, date_dernier = 0, pd.NaT
        for etape in wf.etapes:
            serie = dates.get(etape.code)
            d = serie.get(idx, pd.NaT) if serie is not None else pd.NaT
            if pd.notna(d):
                dernier, date_dernier = etape.ordre, d
        if dernier and wf.etapes[dernier - 1].finale:
            courant = wf.etapes[dernier - 1]
        else:
            courant = wf.etapes[min(dernier, wf.nb_etapes - 1)]
        codes.append(courant.code)
        entrees.append(date_dernier)
    df["etape_code"] = pd.Series(codes, index=df.index, dtype="string")
    df["etape"] = df["etape"].fillna(df["etape_code"])
    entrees_s = pd.Series(entrees, index=df.index, dtype="datetime64[ns]")
    df["date_entree_etape"] = df["date_entree_etape"].fillna(entrees_s)
    return df


def empreinte(contenu: bytes) -> str:
    return hashlib.sha256(contenu).hexdigest()[:16]


def charger(source: str | Path | bytes | BinaryIO, config: Config, nom: str | None = None,
            reference: datetime | None = None) -> Extraction:
    """Charge une extraction depuis un chemin, des octets ou un fichier ouvert."""
    if isinstance(source, (str, Path)):
        chemin = config.chemin(source)
        contenu = chemin.read_bytes()
        nom = nom or chemin.name
        libelle = str(chemin)
    elif isinstance(source, bytes):
        contenu = source
        libelle = nom or "fichier importé"
    else:
        contenu = source.read()
        nom = nom or getattr(source, "name", "import.xlsx")
        libelle = nom
    if not nom:
        raise ValueError("Nom de fichier requis pour déterminer le format.")
    brut = lire_fichier(contenu, nom, config)
    sites, trouvees, manquantes, avert = normaliser(brut, config, reference)
    return Extraction(
        sites=sites, brut=brut, colonnes_trouvees=trouvees, colonnes_manquantes=manquantes,
        empreinte=empreinte(contenu), source=libelle, avertissements=avert,
    )
