"""Génère un journal de temps fictif cohérent avec l'extraction d'exemple.

Usage : python scripts/generer_pointages_exemple.py [--mois 6] [--sortie chemin.csv]
Les données sont entièrement inventées. Quelques anomalies sont glissées volontairement
(jours non pointés, journée surchargée, site inconnu, week-end) pour illustrer les contrôles.
"""
from __future__ import annotations

import argparse
import random
import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from act import charger, charger_config, gestion, pointage  # noqa: E402

ACTIVITES_PROFIL = {
    "Chargé d'affaires": {"ADMIN_SITE": 4, "SUIVI": 3, "DEPL": 2, "NEGO": 1},
    "Négociateur": {"NEGO": 6, "DEPL": 2, "ADMIN_SITE": 1},
    "Bureau d'études": {"ETUDE": 5, "VT": 3, "DEPL": 1},
    "Conducteur de travaux": {"SUIVI": 5, "MES": 2, "DEPL": 2},
}
INTERNES = {"REUNION": 3, "FORMATION": 1}


def tirer(rnd: random.Random, poids: dict[str, float]) -> str:
    return rnd.choices(list(poids), weights=list(poids.values()))[0]


def generer(mois: int = 6, graine: int = 7, aujourd_hui: date | None = None) -> pd.DataFrame:
    rnd = random.Random(graine)
    cfg = charger_config()
    aujourd_hui = aujourd_hui or date.today()
    p = pointage.parametres(cfg)
    sites = charger(cfg.source["chemin"], cfg).sites
    budgets = gestion.budgets_sites(sites, cfg).set_index("site_id")

    # Heures « cibles » par site : budget acquis × facteur de dérive (quelques sites dérivent nettement).
    cibles: dict[str, float] = {}
    fin_site: dict[str, date] = {}
    for _, s in sites.iterrows():
        sid = str(s["site_id"])
        part = gestion.part_acquise(s["etape_ordre"], bool(s["termine"]), cfg)
        if s["abandonne"]:
            part = 0.3
        facteur = rnd.lognormvariate(0, 0.18) * (rnd.choice([1.5, 1.8, 2.2]) if rnd.random() < 0.12 else 1.0)
        cibles[sid] = budgets.loc[sid, "budget_heures"] * part * facteur
        if s["termine"] and pd.notna(s["date_entree_etape"]):
            fin_site[sid] = s["date_entree_etape"].date()
        elif s["abandonne"] and pd.notna(s["date_maj"]):
            fin_site[sid] = s["date_maj"].date()
    responsable = sites.set_index(sites["site_id"].astype(str))["responsable"].to_dict()

    debut = (aujourd_hui - timedelta(days=30 * mois)).replace(day=1)
    jours = pointage.jours_ouvres(debut, aujourd_hui)
    capacite = len(jours) * p["heures_jour"] * len(cfg.gestion["collaborateurs"]) * 0.85
    echelle = min(1.0, capacite / max(sum(cibles.values()), 1))
    reste = {k: v * echelle for k, v in cibles.items()}

    taux = gestion.taux_horaires(cfg)
    lignes = []
    retardataires = {"BE 2": 4, "CA Est": 2}  # derniers jours ouvrés non pointés
    for nom, (profil, _) in taux.items():
        for i, jour in enumerate(jours):
            if nom in retardataires and i >= len(jours) - retardataires[nom]:
                continue
            if rnd.random() < 0.04:
                lignes.append({"date": jour, "collaborateur": nom, "activite": "ABSENCE", "site_id": None,
                               "heures": p["heures_jour"], "commentaire": "Congés"})
                continue
            total = p["heures_jour"] + rnd.choice([0, 0, 0, 0, 0.5, 1])
            nb = rnd.choice([1, 2, 2, 3])
            coupes = sorted(rnd.sample(range(1, int(total * 4)), nb - 1)) if nb > 1 else []
            bornes = [0, *coupes, int(total * 4)]
            for a, b in zip(bornes, bornes[1:]):
                h = (b - a) / 4
                candidats = [sid for sid, r in reste.items() if r > 0 and (sid not in fin_site or jour <= fin_site[sid])
                             and (profil != "Chargé d'affaires" or responsable.get(sid) == nom)]
                if rnd.random() < 0.12 or not candidats:
                    lignes.append({"date": jour, "collaborateur": nom, "activite": tirer(rnd, INTERNES),
                                   "site_id": None, "heures": h, "commentaire": None})
                    continue
                sid = rnd.choices(candidats, weights=[reste[c] for c in candidats])[0]
                reste[sid] -= h
                lignes.append({"date": jour, "collaborateur": nom, "activite": tirer(rnd, ACTIVITES_PROFIL[profil]),
                               "site_id": sid, "heures": h, "commentaire": None})

    # Anomalies volontaires.
    dernier = jours[-6]
    samedi = dernier + timedelta(days=(5 - dernier.weekday()) % 7 or 7)
    site_au_hasard = str(sites.loc[~sites["termine"] & ~sites["abandonne"], "site_id"].iloc[0])
    lignes += [
        {"date": dernier, "collaborateur": "CTX 1", "activite": "SUIVI", "site_id": site_au_hasard, "heures": 4,
         "commentaire": "Réception tardive"},
        {"date": jours[-3], "collaborateur": "Négo 1", "activite": "NEGO", "site_id": "999999", "heures": 2,
         "commentaire": "Code site erroné"},
        {"date": min(samedi, aujourd_hui), "collaborateur": "CTX 2", "activite": "SUIVI", "site_id": site_au_hasard,
         "heures": 5, "commentaire": "Intervention urgente"},
    ]
    df = pointage.typer(pd.DataFrame(lignes))
    df["saisi_le"] = df["date"] + pd.Timedelta(hours=18)
    return df


def main() -> None:
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--mois", type=int, default=6)
    a.add_argument("--graine", type=int, default=7)
    a.add_argument("--sortie", default=str(RACINE / "data/exemple/pointages_exemple.csv"))
    args = a.parse_args()
    df = generer(args.mois, args.graine)
    sortie = Path(args.sortie)
    pointage.enregistrer_journal(df, sortie)
    print(f"{len(df)} pointages ({df['heures'].sum():.0f} h) écrits dans {sortie}")


if __name__ == "__main__":
    main()
