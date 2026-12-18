"""Pointage des temps : journal, import, contrôles de saisie et taux de saisie."""
from __future__ import annotations

import io
import os
import tempfile
import uuid
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from .config import Config, normaliser_texte
from .loader import convertir_dates, trouver_colonne

COLONNES = ["id", "date", "collaborateur", "activite", "site_id", "heures", "commentaire", "saisi_le"]
GRAVITES = ["critique", "haute", "moyenne", "basse"]

# Intitulés acceptés à l'import (casse, accents et espaces ignorés).
SYNONYMES_IMPORT = {
    "date": ["date", "jour", "date pointage"],
    "collaborateur": ["collaborateur", "nom", "salarie", "salarié", "ressource", "intervenant"],
    "activite": ["activite", "activité", "tache", "tâche", "nature"],
    "site_id": ["site_id", "code site", "site", "id site", "g2r"],
    "heures": ["heures", "duree", "durée", "temps", "nb heures", "h"],
    "commentaire": ["commentaire", "commentaires", "observation", "libelle", "libellé"],
}


# --------------------------------------------------------------------------- paramètres
def parametres(config: Config) -> dict:
    p = (config.gestion.get("pointage") or {})
    return {
        "fichier": config.chemin(p.get("fichier", "data/pointage/pointages.sqlite")),
        "heures_jour": float(p.get("heures_jour", 7)),
        "max_heures_jour": float(p.get("max_heures_jour", 10)),
        "pas_heures": float(p.get("pas_heures", 0.25)),
    }


def activites(config: Config) -> pd.DataFrame:
    lignes = config.gestion.get("activites") or []
    df = pd.DataFrame(lignes, columns=["code", "libelle", "imputable"])
    df["imputable"] = df["imputable"].fillna(True).astype(bool)
    return df


def collaborateurs(config: Config) -> list[str]:
    return [str(c["nom"]) for c in (config.gestion.get("collaborateurs") or [])]


def trouver_activite(valeur, config: Config) -> str | None:
    """Code d'activité correspondant à un code ou un libellé (insensible à la casse/accents)."""
    cible = normaliser_texte(valeur)
    if not cible:
        return None
    for a in config.gestion.get("activites") or []:
        if cible in (normaliser_texte(a["code"]), normaliser_texte(a.get("libelle"))):
            return str(a["code"])
    return None


# --------------------------------------------------------------------------- journal
def journal_vide() -> pd.DataFrame:
    return typer(pd.DataFrame(columns=COLONNES))


def typer(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for c in COLONNES:
        if c not in df.columns:
            df[c] = pd.NA
    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.normalize()
    df["saisi_le"] = pd.to_datetime(df["saisi_le"], errors="coerce")
    df["heures"] = pd.to_numeric(df["heures"], errors="coerce").astype(float)
    for c in ["id", "collaborateur", "activite", "site_id", "commentaire"]:
        df[c] = df[c].astype("string").str.strip().replace({"": pd.NA})
    manquants = df["id"].isna()
    if manquants.any():
        df.loc[manquants, "id"] = [nouvel_id() for _ in range(int(manquants.sum()))]
    return df[COLONNES].reset_index(drop=True)


def nouvel_id() -> str:
    return uuid.uuid4().hex[:12]


def lire_journal(chemin: Path) -> pd.DataFrame:
    if not chemin.exists():
        return journal_vide()
    df = pd.read_csv(chemin, sep=";", encoding="utf-8-sig", dtype=str)
    df["date"] = pd.to_datetime(df.get("date"), format="%Y-%m-%d", errors="coerce")
    df["saisi_le"] = pd.to_datetime(df.get("saisi_le"), errors="coerce")
    return typer(df)


def enregistrer_journal(df: pd.DataFrame, chemin: Path) -> None:
    """Écriture atomique (fichier temporaire puis remplacement) pour ne jamais laisser un journal tronqué."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    sortie = typer(df).sort_values(["date", "collaborateur", "saisi_le"], na_position="last")
    sortie = sortie.assign(date=sortie["date"].dt.strftime("%Y-%m-%d"),
                           saisi_le=sortie["saisi_le"].dt.strftime("%Y-%m-%d %H:%M:%S"))
    fd, tmp = tempfile.mkstemp(dir=chemin.parent, suffix=".tmp")
    os.close(fd)
    try:
        sortie.to_csv(tmp, sep=";", index=False, encoding="utf-8-sig")
        os.replace(tmp, chemin)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def ajouter(journal: pd.DataFrame, lignes: pd.DataFrame | list[dict]) -> pd.DataFrame:
    nouvelles = typer(pd.DataFrame(lignes))
    nouvelles["saisi_le"] = nouvelles["saisi_le"].fillna(pd.Timestamp.now().floor("s"))
    if journal.empty:
        return nouvelles
    return pd.concat([journal, nouvelles], ignore_index=True)


def remplacer(journal: pd.DataFrame, ids_vue: set[str], edite: pd.DataFrame) -> pd.DataFrame:
    """Remplace les lignes d'une vue filtrée par leur version éditée (ajouts et suppressions compris)."""
    reste = journal[~journal["id"].isin(ids_vue)]
    edite = typer(edite)
    edite["saisi_le"] = edite["saisi_le"].fillna(pd.Timestamp.now().floor("s"))
    return pd.concat([reste, edite], ignore_index=True) if not reste.empty else edite


def valider(df: pd.DataFrame, config: Config) -> list[str]:
    """Erreurs bloquantes avant enregistrement (une phrase par problème)."""
    erreurs = []
    acts = activites(config).set_index("code")
    for i, l in typer(df).iterrows():
        n = f"Ligne {i + 1}"
        if pd.isna(l["date"]):
            erreurs.append(f"{n} : date manquante ou invalide.")
        if pd.isna(l["collaborateur"]):
            erreurs.append(f"{n} : collaborateur manquant.")
        if pd.isna(l["heures"]) or not 0 < l["heures"] <= 24:
            erreurs.append(f"{n} : nombre d'heures invalide (entre 0 et 24).")
        if pd.isna(l["activite"]) or l["activite"] not in acts.index:
            erreurs.append(f"{n} : activité inconnue ({l['activite'] if pd.notna(l['activite']) else 'vide'}).")
        elif bool(acts.loc[l["activite"], "imputable"]) and pd.isna(l["site_id"]):
            erreurs.append(f"{n} : l'activité « {acts.loc[l['activite'], 'libelle']} » doit être rattachée à un site.")
    return erreurs


# --------------------------------------------------------------------------- import
def importer(contenu: bytes, nom: str, config: Config) -> tuple[pd.DataFrame, list[str]]:
    """Lit un export de temps (xlsx/csv) et le met au format du journal. Retourne (lignes, avertissements)."""
    suffixe = Path(nom).suffix.lower()
    if suffixe in (".csv", ".txt"):
        try:
            brut = pd.read_csv(io.BytesIO(contenu), sep=None, engine="python", encoding="utf-8-sig", dtype=str)
        except UnicodeDecodeError:
            brut = pd.read_csv(io.BytesIO(contenu), sep=None, engine="python", encoding="latin-1", dtype=str)
    elif suffixe in (".xlsx", ".xlsm", ".xls"):
        brut = pd.read_excel(io.BytesIO(contenu), dtype=object)
    else:
        raise ValueError(f"Format non pris en charge : {suffixe} (attendu : xlsx, xls, csv)")
    brut = brut.dropna(how="all")
    brut.columns = [str(c).strip() for c in brut.columns]
    avert = []
    df = pd.DataFrame(index=brut.index)
    for champ, candidats in SYNONYMES_IMPORT.items():
        col = trouver_colonne(list(brut.columns), candidats)
        df[champ] = brut[col] if col else pd.NA
        if col is None and champ in ("date", "collaborateur", "heures"):
            avert.append(f"Colonne « {champ} » introuvable dans le fichier.")
    df["date"] = convertir_dates(df["date"]) if df["date"].notna().any() else pd.NaT
    df["heures"] = pd.to_numeric(df["heures"].astype("string").str.replace(",", ".", regex=False), errors="coerce")
    codes = df["activite"].map(lambda v: trouver_activite(v, config))
    inconnues = df.loc[codes.isna() & df["activite"].notna(), "activite"].astype(str).unique().tolist()
    if inconnues:
        avert.append("Activités non reconnues (à ajouter dans config/gestion.yaml) : " + ", ".join(inconnues[:10]))
    df["activite"] = codes.fillna(df["activite"])
    return typer(df), avert


def doublons(journal: pd.DataFrame, nouvelles: pd.DataFrame) -> pd.Series:
    """Masque des nouvelles lignes déjà présentes à l'identique dans le journal."""
    cle = ["date", "collaborateur", "activite", "site_id", "heures"]
    if journal.empty:
        return pd.Series(False, index=nouvelles.index)
    existant = set(map(tuple, journal[cle].astype(str).values))
    return nouvelles[cle].astype(str).apply(tuple, axis=1).isin(existant)


# --------------------------------------------------------------------------- calendrier
def _paques(annee: int) -> date:
    a, b, c = annee % 19, annee // 100, annee % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l_) // 451
    mois = (h + l_ - 7 * m + 114) // 31
    jour = (h + l_ - 7 * m + 114) % 31 + 1
    return date(annee, mois, jour)


def jours_feries(annee: int) -> set[date]:
    """Jours fériés nationaux français."""
    p = _paques(annee)
    fixes = [(1, 1), (5, 1), (5, 8), (7, 14), (8, 15), (11, 1), (11, 11), (12, 25)]
    return {date(annee, m, j) for m, j in fixes} | {p + timedelta(days=1), p + timedelta(days=39), p + timedelta(days=50)}


def jours_ouvres(debut: date, fin: date) -> list[date]:
    if fin < debut:
        return []
    feries = set().union(*(jours_feries(a) for a in range(debut.year, fin.year + 1)))
    jours = (debut + timedelta(days=i) for i in range((fin - debut).days + 1))
    return [j for j in jours if j.weekday() < 5 and j not in feries]


# --------------------------------------------------------------------------- contrôles
def _anomalie(l, type_: str, gravite: str, message: str) -> dict:
    return {"date": l.get("date"), "collaborateur": l.get("collaborateur"), "site_id": l.get("site_id"),
            "type": type_, "gravite": gravite, "message": message}


def taux_saisie(journal: pd.DataFrame, config: Config, debut: date, fin: date,
                aujourd_hui: date | None = None) -> pd.DataFrame:
    """Par collaborateur : heures attendues vs pointées sur la période, jours non ou mal pointés."""
    p = parametres(config)
    aujourd_hui = aujourd_hui or date.today()
    ouvres = jours_ouvres(debut, min(fin, aujourd_hui))
    acts = activites(config).set_index("code")["imputable"]
    j = journal[(journal["date"] >= pd.Timestamp(debut)) & (journal["date"] <= pd.Timestamp(fin))]
    noms = list(dict.fromkeys(collaborateurs(config) + sorted(j["collaborateur"].dropna().unique())))
    lignes = []
    for nom in noms:
        jc = j[j["collaborateur"] == nom]
        par_jour = jc.groupby(jc["date"].dt.date)["heures"].sum()
        manquants = [d for d in ouvres if par_jour.get(d, 0) == 0]
        incomplets = [d for d in ouvres if 0 < par_jour.get(d, 0) < p["heures_jour"]]
        heures = float(jc["heures"].sum())
        imputees = float(jc.loc[jc["activite"].map(acts).fillna(False).astype(bool), "heures"].sum())
        attendues = len(ouvres) * p["heures_jour"]
        lignes.append({
            "collaborateur": nom,
            "jours_ouvres": len(ouvres),
            "heures_attendues": attendues,
            "heures_pointees": heures,
            "taux_saisie_pct": round(heures / attendues * 100, 0) if attendues else None,
            "heures_sur_sites": imputees,
            "taux_imputation_pct": round(imputees / heures * 100, 0) if heures else None,
            "jours_non_pointes": len(manquants),
            "jours_incomplets": len(incomplets),
            "dates_non_pointees": ", ".join(d.strftime("%d/%m") for d in manquants[:10]) + (" …" if len(manquants) > 10 else ""),
        })
    return pd.DataFrame(lignes)


def controles(journal: pd.DataFrame, sites: pd.DataFrame | None, config: Config, debut: date, fin: date,
              aujourd_hui: date | None = None) -> pd.DataFrame:
    """Anomalies de pointage sur la période."""
    p = parametres(config)
    aujourd_hui = aujourd_hui or date.today()
    acts = activites(config).set_index("code")
    j = journal[(journal["date"] >= pd.Timestamp(debut)) & (journal["date"] <= pd.Timestamp(fin))]
    lignes: list[dict] = []

    feries = set().union(*(jours_feries(a) for a in range(debut.year, fin.year + 1)))
    for _, l in j.iterrows():
        d = l["date"].date()
        if d > aujourd_hui:
            lignes.append(_anomalie(l, "Date future", "haute", f"Pointage daté du {d:%d/%m/%Y}, dans le futur"))
        elif d.weekday() >= 5 or d in feries:
            lignes.append(_anomalie(l, "Jour non ouvré", "basse",
                                    f"{l['heures']:g} h pointées un {'week-end' if d.weekday() >= 5 else 'jour férié'}"))
        if l["activite"] not in acts.index:
            lignes.append(_anomalie(l, "Activité inconnue", "moyenne", f"Activité « {l['activite']} » absente du référentiel"))
        elif bool(acts.loc[l["activite"], "imputable"]) and pd.isna(l["site_id"]):
            lignes.append(_anomalie(l, "Site manquant", "haute", f"« {acts.loc[l['activite'], 'libelle']} » sans site"))
        elif not bool(acts.loc[l["activite"], "imputable"]) and pd.notna(l["site_id"]):
            lignes.append(_anomalie(l, "Site sur activité interne", "basse",
                                    f"Site {l['site_id']} renseigné sur « {acts.loc[l['activite'], 'libelle']} »"))

    par_jour = j.groupby(["collaborateur", j["date"].dt.date])["heures"].sum().reset_index()
    for _, l in par_jour[par_jour["heures"] > p["max_heures_jour"]].iterrows():
        lignes.append(_anomalie({"date": pd.Timestamp(l["date"]), "collaborateur": l["collaborateur"]}, "Journée surchargée",
                                "moyenne", f"{l['heures']:g} h pointées (max {p['max_heures_jour']:g} h)"))

    if sites is not None and not sites.empty:
        ref = sites.set_index(sites["site_id"].astype(str))
        avec_site = j[j["site_id"].notna()]
        for _, l in avec_site.iterrows():
            sid = str(l["site_id"])
            if sid not in ref.index:
                lignes.append(_anomalie(l, "Site inconnu", "haute", f"Site {sid} absent de l'extraction Fmapp"))
                continue
            s = ref.loc[sid]
            if isinstance(s, pd.DataFrame):
                s = s.iloc[0]
            if bool(s["abandonne"]):
                # La date de mise à jour du site sert de date d'abandon quand elle est connue.
                if pd.isna(s["date_maj"]) or l["date"] > s["date_maj"]:
                    lignes.append(_anomalie(l, "Site abandonné", "moyenne", f"Temps pointé sur le site abandonné {sid}"))
            elif bool(s["termine"]) and pd.notna(s["date_entree_etape"]) and l["date"] > s["date_entree_etape"]:
                lignes.append(_anomalie(l, "Site clôturé", "moyenne",
                                        f"Temps pointé après la clôture du site {sid} ({s['date_entree_etape']:%d/%m/%Y})"))

    saisie = taux_saisie(journal, config, debut, fin, aujourd_hui)
    for _, s in saisie[saisie["jours_non_pointes"] > 0].iterrows():
        lignes.append({"date": pd.NaT, "collaborateur": s["collaborateur"], "site_id": pd.NA, "type": "Jours non pointés",
                       "gravite": "haute" if s["jours_non_pointes"] >= 3 else "moyenne",
                       "message": f"{s['jours_non_pointes']} jour(s) ouvré(s) sans pointage : {s['dates_non_pointees']}"})

    df = pd.DataFrame(lignes, columns=["date", "collaborateur", "site_id", "type", "gravite", "message"])
    if df.empty:
        return df
    df["gravite"] = pd.Categorical(df["gravite"], categories=GRAVITES, ordered=True)
    return df.sort_values(["gravite", "date"], na_position="first").reset_index(drop=True)


def periode_mois(reference: date | None = None) -> tuple[date, date]:
    reference = reference or date.today()
    debut = reference.replace(day=1)
    fin = (debut + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    return debut, fin
