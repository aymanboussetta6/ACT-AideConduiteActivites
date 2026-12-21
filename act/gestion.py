"""Contrôle de gestion : valorisation des temps, budget vs réalisé, valeur acquise, atterrissage et marge.

Principe (volontairement simple) :
- coût réalisé      = heures pointées × taux horaire du collaborateur (profil ou taux individuel) ;
- budget du site    = heures et prix de vente selon le projet (ou fichier de budgets site par site) ;
- valeur acquise    = budget × (parts des étapes terminées + moitié de l'étape en cours) ;
- écart             = réalisé - valeur acquise (positif = on consomme plus que prévu pour l'avancement atteint) ;
- atterrissage      = réalisé + budget non encore acquis (le reste est supposé se dérouler au budget) ;
- marge prévue      = prix de vente - coût à l'atterrissage.
"""
from __future__ import annotations

import io
from datetime import datetime

import pandas as pd

from . import pointage
from .config import Config, normaliser_texte
from .loader import trouver_colonne
from .reporting import _ecrire

STATUTS = ["Budget dépassé", "Dérive critique", "Dérive", "Dans le budget", "Non démarré", "Terminé", "Abandonné"]


# --------------------------------------------------------------------------- valorisation
def taux_horaires(config: Config) -> dict[str, tuple[str, float]]:
    """Nom du collaborateur -> (profil, taux horaire)."""
    profils = {str(k): float(v) for k, v in (config.gestion.get("profils") or {}).items()}
    res = {}
    for c in config.gestion.get("collaborateurs") or []:
        profil = str(c.get("profil", "Autre"))
        taux = c.get("taux_horaire")
        res[str(c["nom"])] = (profil, float(taux) if taux is not None else profils.get(profil, profils.get("Autre", 0.0)))
    return res


def valoriser(journal: pd.DataFrame, config: Config) -> pd.DataFrame:
    """Ajoute profil, taux, coût, libellé d'activité et caractère imputable à chaque pointage."""
    df = journal.copy()
    taux = taux_horaires(config)
    defaut = float((config.gestion.get("profils") or {}).get("Autre", 0.0))
    df["profil"] = df["collaborateur"].map(lambda n: taux.get(n, ("Autre", defaut))[0])
    df["taux_horaire"] = df["collaborateur"].map(lambda n: taux.get(n, ("Autre", defaut))[1]).astype(float)
    df["cout"] = (df["heures"] * df["taux_horaire"]).round(2)
    if "cout_odoo" in df.columns:  # temps lus dans Odoo : on garde le coût calculé par Odoo quand il existe
        odoo = pd.to_numeric(df["cout_odoo"], errors="coerce")
        df["cout"] = odoo.where(odoo.notna() & (odoo != 0), df["cout"]).astype(float).round(2)
        df["taux_horaire"] = (df["cout"] / df["heures"].where(df["heures"] > 0)).round(2).fillna(df["taux_horaire"])
    acts = pointage.activites(config).set_index("code")
    df["activite_libelle"] = df["activite"].map(acts["libelle"]).fillna(df["activite"])
    df["imputable"] = df["activite"].map(acts["imputable"]).fillna(df["site_id"].notna()).astype(bool)
    df["mois"] = df["date"].dt.to_period("M").astype(str)
    return df


# --------------------------------------------------------------------------- budgets
def taux_budget(config: Config) -> float:
    b = config.gestion.get("budgets") or {}
    if b.get("taux_horaire") is not None:
        return float(b["taux_horaire"])
    profils = [float(v) for v in (config.gestion.get("profils") or {}).values()]
    return sum(profils) / len(profils) if profils else 0.0


def budgets_sites(sites: pd.DataFrame, config: Config, fichier: pd.DataFrame | None = None) -> pd.DataFrame:
    """Budget (heures, prix de vente) de chaque site : par projet, remplacé par le fichier de budgets s'il existe."""
    b = config.gestion.get("budgets") or {}
    par_projet = {normaliser_texte(k): v for k, v in (b.get("par_projet") or {}).items()}
    defaut = b.get("defaut") or {"heures": 0, "prix_vente": 0}

    def du_projet(projet, cle):
        return float((par_projet.get(normaliser_texte(projet)) or defaut).get(cle, 0) or 0)

    res = pd.DataFrame({
        "site_id": sites["site_id"].astype(str),
        "budget_heures": sites["projet"].map(lambda p: du_projet(p, "heures")).astype(float),
        "prix_vente": sites["projet"].map(lambda p: du_projet(p, "prix_vente")).astype(float),
        "source_budget": "projet",
    })
    if fichier is None and b.get("fichier"):
        chemin = config.chemin(b["fichier"])
        if chemin.exists():
            fichier = lire_budgets(chemin.read_bytes(), chemin.name)
    if fichier is not None and not fichier.empty:
        f = fichier.drop_duplicates("site_id", keep="last").set_index("site_id")
        connus = res["site_id"].isin(f.index)
        for col in ["budget_heures", "prix_vente"]:
            valeurs = res.loc[connus, "site_id"].map(f[col])
            res.loc[connus, col] = valeurs.fillna(res.loc[connus, col]).astype(float)
        res.loc[connus, "source_budget"] = "fichier"
    return res


def lire_budgets(contenu: bytes, nom: str) -> pd.DataFrame:
    if nom.lower().endswith((".csv", ".txt")):
        brut = pd.read_csv(io.BytesIO(contenu), sep=None, engine="python", encoding="utf-8-sig", dtype=str)
    else:
        brut = pd.read_excel(io.BytesIO(contenu), dtype=object)
    cols = list(brut.columns)
    c_site = trouver_colonne(cols, ["site_id", "code site", "site", "id site"])
    c_h = trouver_colonne(cols, ["heures", "budget heures", "budget_heures", "heures budget"])
    c_pv = trouver_colonne(cols, ["prix_vente", "prix vente", "ca", "chiffre d'affaires", "montant"])
    if c_site is None:
        raise ValueError("Fichier de budgets : colonne site_id / code site introuvable.")

    def nombre(col):
        if col is None:
            return pd.Series(float("nan"), index=brut.index)
        return pd.to_numeric(brut[col].astype("string").str.replace(",", ".", regex=False).str.replace(" ", "", regex=False),
                             errors="coerce")

    return pd.DataFrame({"site_id": brut[c_site].astype("string").str.strip(),
                         "budget_heures": nombre(c_h), "prix_vente": nombre(c_pv)}).dropna(subset=["site_id"])


def chemin_budgets(config: Config):
    fichier = (config.gestion.get("budgets") or {}).get("fichier") or "data/pointage/budgets_sites.csv"
    return config.chemin(fichier)


def enregistrer_budgets(nouveaux: pd.DataFrame, config: Config) -> int:
    """Ajoute ou met à jour des budgets site par site dans le fichier de budgets. Retourne le nombre de sites."""
    chemin = chemin_budgets(config)
    existants = lire_budgets(chemin.read_bytes(), chemin.name) if chemin.exists() else nouveaux.iloc[0:0]
    tout = pd.concat([existants, nouveaux], ignore_index=True).drop_duplicates("site_id", keep="last")
    chemin.parent.mkdir(parents=True, exist_ok=True)
    tout.rename(columns={"budget_heures": "heures"}).to_csv(chemin, sep=";", index=False, encoding="utf-8-sig")
    return len(nouveaux)


def part_acquise(etape_ordre, termine: bool, config: Config) -> float:
    """Part du budget « gagnée » par l'avancement : étapes terminées + moitié de l'étape en cours."""
    if termine:
        return 1.0
    if pd.isna(etape_ordre):
        return 0.0
    rep = (config.gestion.get("budgets") or {}).get("repartition_etapes") or {}
    etapes = config.workflow.etapes
    if rep:
        parts = [float(rep.get(e.code, 0) or 0) for e in etapes]
    else:  # par défaut : parts égales entre les étapes non finales
        parts = [0.0 if e.finale else 1.0 for e in etapes]
    total = sum(parts) or 1.0
    i = int(etape_ordre) - 1
    return min((sum(parts[:i]) + parts[i] / 2) / total, 1.0)


# --------------------------------------------------------------------------- synthèses
def synthese_sites(sites: pd.DataFrame, journal_val: pd.DataFrame, config: Config,
                   budgets: pd.DataFrame | None = None) -> pd.DataFrame:
    """Une ligne par site : budget, réalisé, valeur acquise, écart, atterrissage, marge et statut."""
    seuils = config.gestion.get("seuils") or {}
    derive, critique = float(seuils.get("derive_pct", 10)), float(seuils.get("critique_pct", 30))
    h_min = float(seuils.get("heures_min", 4))
    tb = taux_budget(config)

    budgets = budgets if budgets is not None else budgets_sites(sites, config)
    j = journal_val[journal_val["site_id"].notna()]
    realise = j.groupby(j["site_id"].astype(str)).agg(heures_realisees=("heures", "sum"), cout_realise=("cout", "sum"),
                                                      dernier_pointage=("date", "max"))
    base = sites[["site_id", "site_nom", "projet", "region", "responsable", "etape_libelle", "etape_ordre",
                  "avancement_pct", "termine", "abandonne"]].copy()
    base["site_id"] = base["site_id"].astype(str)
    df = base.merge(budgets, on="site_id", how="left").merge(realise, left_on="site_id", right_index=True, how="left")
    df[["heures_realisees", "cout_realise"]] = df[["heures_realisees", "cout_realise"]].fillna(0.0)

    df["part_acquise_pct"] = pd.Series([round(part_acquise(o, t, config) * 100, 1)
                                        for o, t in zip(df["etape_ordre"], df["termine"])], index=df.index, dtype=float)
    df[["budget_heures", "prix_vente"]] = df[["budget_heures", "prix_vente"]].astype(float)
    df[["termine", "abandonne"]] = df[["termine", "abandonne"]].astype(bool)
    df.loc[df["abandonne"], "part_acquise_pct"] = 0.0
    df["heures_acquises"] = (df["budget_heures"] * df["part_acquise_pct"] / 100).round(1)
    df["ecart_heures"] = (df["heures_realisees"] - df["heures_acquises"]).round(1)
    df["ecart_pct"] = (df["ecart_heures"] / df["heures_acquises"].where(df["heures_acquises"] > 0) * 100).round(0)
    df["consommation_pct"] = (df["heures_realisees"] / df["budget_heures"].where(df["budget_heures"] > 0) * 100).round(0)

    reste = (df["budget_heures"] - df["heures_acquises"]).clip(lower=0)
    reste = reste.where(~(df["termine"] | df["abandonne"]), 0.0)
    df["atterrissage_heures"] = (df["heures_realisees"] + reste).round(1)
    df["budget_cout"] = (df["budget_heures"] * tb).round(0)
    df["atterrissage_cout"] = (df["cout_realise"] + reste * tb).round(0)
    df["prix_vente"] = df["prix_vente"].where(~df["abandonne"], 0.0)  # un site abandonné n'est pas facturé
    df["marge_prevue"] = (df["prix_vente"] - df["atterrissage_cout"]).round(0)
    df["marge_pct"] = (df["marge_prevue"] / df["prix_vente"].where(df["prix_vente"] > 0) * 100).round(1)

    def statut(l) -> str:
        if l["abandonne"]:
            return "Abandonné"
        if l["budget_heures"] > 0 and l["heures_realisees"] > l["budget_heures"]:
            return "Budget dépassé"
        if l["termine"]:
            return "Terminé"
        if l["heures_realisees"] == 0:
            return "Non démarré"
        if l["heures_acquises"] < h_min:
            return "Dans le budget" if l["heures_realisees"] <= h_min * (1 + derive / 100) else "Dérive"
        if pd.notna(l["ecart_pct"]) and l["ecart_pct"] > critique:
            return "Dérive critique"
        if pd.notna(l["ecart_pct"]) and l["ecart_pct"] > derive:
            return "Dérive"
        return "Dans le budget"

    df["statut_gestion"] = pd.Categorical(df.apply(statut, axis=1), categories=STATUTS, ordered=True)
    colonnes = ["site_id", "site_nom", "projet", "region", "responsable", "etape_libelle", "statut_gestion",
                "avancement_pct", "part_acquise_pct", "budget_heures", "heures_realisees", "heures_acquises",
                "ecart_heures", "ecart_pct", "consommation_pct", "atterrissage_heures", "budget_cout", "cout_realise",
                "atterrissage_cout", "prix_vente", "marge_prevue", "marge_pct", "dernier_pointage", "source_budget",
                "termine", "abandonne"]
    return df[colonnes].sort_values(["statut_gestion", "ecart_heures"], ascending=[True, False]).reset_index(drop=True)


def synthese_par(synth: pd.DataFrame, champ: str) -> pd.DataFrame:
    df = synth.assign(**{champ: synth[champ].fillna("Non renseigné")})
    df["en_derive"] = df["statut_gestion"].isin(["Dérive", "Dérive critique", "Budget dépassé"])
    g = df.groupby(champ).agg(
        sites=("site_id", "count"), sites_en_derive=("en_derive", "sum"),
        budget_heures=("budget_heures", "sum"), heures_realisees=("heures_realisees", "sum"),
        heures_acquises=("heures_acquises", "sum"), atterrissage_heures=("atterrissage_heures", "sum"),
        cout_realise=("cout_realise", "sum"), atterrissage_cout=("atterrissage_cout", "sum"),
        prix_vente=("prix_vente", "sum"), marge_prevue=("marge_prevue", "sum"),
    ).reset_index()
    g["ecart_heures"] = (g["heures_realisees"] - g["heures_acquises"]).round(1)
    g["ecart_pct"] = (g["ecart_heures"] / g["heures_acquises"].where(g["heures_acquises"] > 0) * 100).round(0)
    g["marge_pct"] = (g["marge_prevue"] / g["prix_vente"].where(g["prix_vente"] > 0) * 100).round(1)
    for c in ["budget_heures", "heures_realisees", "heures_acquises", "atterrissage_heures"]:
        g[c] = g[c].round(1)
    for c in ["cout_realise", "atterrissage_cout", "prix_vente", "marge_prevue"]:
        g[c] = g[c].round(0)
    return g.sort_values("ecart_heures", ascending=False)


def indicateurs(synth: pd.DataFrame, journal_val: pd.DataFrame) -> dict:
    acquis = float(synth["heures_acquises"].sum())
    realise_sites = float(synth["heures_realisees"].sum())
    ca = float(synth["prix_vente"].sum())
    marge = float(synth["marge_prevue"].sum())
    return {
        "heures_pointees": float(journal_val["heures"].sum()),
        "heures_imputees": float(journal_val.loc[journal_val["imputable"], "heures"].sum()),
        "heures_internes": float(journal_val.loc[~journal_val["imputable"], "heures"].sum()),
        "cout_total": float(journal_val["cout"].sum()),
        "heures_sites": realise_sites,
        "cout_sites": float(synth["cout_realise"].sum()),
        "heures_acquises": acquis,
        "ecart_heures": realise_sites - acquis,
        "ecart_pct": (realise_sites - acquis) / acquis * 100 if acquis else 0.0,
        "budget_heures": float(synth["budget_heures"].sum()),
        "atterrissage_heures": float(synth["atterrissage_heures"].sum()),
        "ca_prevu": ca,
        "marge_prevue": marge,
        "marge_pct": marge / ca * 100 if ca else 0.0,
        "sites_en_derive": int(synth["statut_gestion"].isin(["Dérive", "Dérive critique", "Budget dépassé"]).sum()),
    }


def _ventiler(journal_val: pd.DataFrame) -> pd.DataFrame:
    return journal_val.assign(heures_sites=journal_val["heures"].where(journal_val["imputable"], 0.0),
                              heures_internes=journal_val["heures"].where(~journal_val["imputable"], 0.0),
                              site_impute=journal_val["site_id"].where(journal_val["imputable"]))


def mensuel(journal_val: pd.DataFrame) -> pd.DataFrame:
    g = _ventiler(journal_val).groupby("mois").agg(heures_sites=("heures_sites", "sum"),
                                                   heures_internes=("heures_internes", "sum"), cout=("cout", "sum"))
    return g.reset_index().sort_values("mois")


def par_collaborateur(journal_val: pd.DataFrame) -> pd.DataFrame:
    g = _ventiler(journal_val).groupby(["collaborateur", "profil"]).agg(
        heures=("heures", "sum"), heures_sites=("heures_sites", "sum"),
        sites_distincts=("site_impute", "nunique"), cout=("cout", "sum"),
    ).reset_index()
    g["taux_imputation_pct"] = (g["heures_sites"] / g["heures"].where(g["heures"] > 0) * 100).round(0)
    return g.sort_values("heures", ascending=False)


def par_activite(journal_val: pd.DataFrame) -> pd.DataFrame:
    return (journal_val.groupby("activite_libelle").agg(heures=("heures", "sum"), cout=("cout", "sum"))
            .reset_index().sort_values("heures", ascending=False))


# --------------------------------------------------------------------------- alertes & export
def alertes(synth: pd.DataFrame) -> pd.DataFrame:
    """Alertes au format du module alertes, pour alimenter le plan d'actions."""
    gravites = {"Budget dépassé": "critique", "Dérive critique": "haute", "Dérive": "moyenne"}
    sel = synth[synth["statut_gestion"].isin(list(gravites)) & ~synth["termine"] & ~synth["abandonne"]]
    lignes = []
    for _, s in sel.iterrows():
        statut = str(s["statut_gestion"])
        if statut == "Budget dépassé":
            msg = f"{s['heures_realisees']:g} h pointées pour un budget de {s['budget_heures']:g} h"
        else:
            msg = (f"{s['heures_realisees']:g} h pointées pour {s['heures_acquises']:g} h acquises à cet avancement "
                   f"(+{s['ecart_heures']:g} h)")
        lignes.append({"site_id": s["site_id"], "site_nom": s["site_nom"], "region": s["region"],
                       "responsable": s["responsable"], "etape_libelle": s["etape_libelle"],
                       "type": "Dérive budget", "gravite": gravites[statut], "message": msg, "valeur": s["ecart_heures"]})
    return pd.DataFrame(lignes)


def export_excel(synth: pd.DataFrame, journal_val: pd.DataFrame, saisie: pd.DataFrame | None = None,
                 anomalies: pd.DataFrame | None = None) -> bytes:
    kpi = indicateurs(synth, journal_val)
    synthese = pd.DataFrame([
        ("Date du rapport", datetime.now().strftime("%d/%m/%Y %H:%M")),
        ("Heures pointées", round(kpi["heures_pointees"], 1)),
        ("dont sur sites", round(kpi["heures_imputees"], 1)),
        ("dont internes", round(kpi["heures_internes"], 1)),
        ("Coût total des temps (€)", round(kpi["cout_total"])),
        ("Heures sites du périmètre", round(kpi["heures_sites"], 1)),
        ("Valeur acquise (h)", round(kpi["heures_acquises"], 1)),
        ("Écart réalisé - acquis (h)", round(kpi["ecart_heures"], 1)),
        ("Écart (%)", round(kpi["ecart_pct"], 1)),
        ("Budget total (h)", round(kpi["budget_heures"], 1)),
        ("Atterrissage (h)", round(kpi["atterrissage_heures"], 1)),
        ("CA prévu (€)", round(kpi["ca_prevu"])),
        ("Marge prévue (€)", round(kpi["marge_prevue"])),
        ("Marge prévue (%)", round(kpi["marge_pct"], 1)),
        ("Sites en dérive", kpi["sites_en_derive"]),
    ], columns=["Indicateur", "Valeur"])
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        for nom, df in feuilles(synth, journal_val, saisie, anomalies, synthese).items():
            _ecrire(writer, df, nom)
    return buffer.getvalue()


def feuilles(synth: pd.DataFrame, journal_val: pd.DataFrame, saisie: pd.DataFrame | None = None,
             anomalies: pd.DataFrame | None = None, synthese: pd.DataFrame | None = None) -> dict[str, pd.DataFrame]:
    """Onglets du reporting de gestion (réutilisés par le rapport principal)."""
    res: dict[str, pd.DataFrame] = {}
    if synthese is not None:
        res["Synthèse gestion"] = synthese
    res["Gestion par site"] = synth.drop(columns=["termine", "abandonne"]).assign(
        statut_gestion=synth["statut_gestion"].astype(str))
    res["Gestion par projet"] = synthese_par(synth, "projet")
    res["Gestion par région"] = synthese_par(synth, "region")
    res["Temps par mois"] = mensuel(journal_val)
    res["Temps par collaborateur"] = par_collaborateur(journal_val)
    if saisie is not None and not saisie.empty:
        res["Taux de saisie"] = saisie
    if anomalies is not None and not anomalies.empty:
        res["Contrôles pointage"] = anomalies.assign(gravite=anomalies["gravite"].astype(str))
    res["Journal des temps"] = journal_val[["date", "collaborateur", "profil", "activite_libelle", "site_id", "heures",
                                            "taux_horaire", "cout", "commentaire"]]
    return res
