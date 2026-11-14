"""Génère une extraction fictive au format « Fmapp-like » pour tester ACT.

Usage : python scripts/generer_exemple.py [nb_sites] [--sortie chemin.xlsx]
Les données sont entièrement inventées.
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

from act.config import charger_config  # noqa: E402

REGIONS = {
    "Auvergne-Rhône-Alpes": ["01", "38", "42", "69", "73", "74"],
    "Île-de-France": ["75", "77", "78", "91", "92", "93", "94", "95"],
    "Provence-Alpes-Côte d'Azur": ["06", "13", "83", "84"],
    "Occitanie": ["31", "34", "30"],
}
RESPONSABLES = ["CA Nord", "CA Sud", "CA Est", "CA Ouest", "CA Centre"]
PRESTATAIRES = ["Presta A", "Presta B", "Presta C"]
PROJETS = ["Nouveau site 5G", "Upgrade C10", "Densification", "Swap"]
STATUTS = ["En cours"] * 12 + ["Bloqué", "En attente bailleur", "Suspendu"]
COMMENTAIRES = ["", "", "", "Attente accord bailleur", "Grue à réserver", "Relance mairie",
                "Matériel en livraison", "Réserve électrique à lever", "VT à replanifier"]


def generer(nb: int, graine: int = 42, aujourd_hui: date | None = None) -> pd.DataFrame:
    rnd = random.Random(graine)
    wf = charger_config().workflow
    aujourd_hui = aujourd_hui or date.today()
    lignes = []
    for i in range(1, nb + 1):
        region = rnd.choice(list(REGIONS))
        dept = rnd.choice(REGIONS[region])
        etape = rnd.choices(wf.etapes, weights=[8, 7, 7, 10, 6, 8, 5, 5, 12][: wf.nb_etapes])[0]
        sla = etape.sla_jours or 20
        jours_etape = int(rnd.triangular(0, sla * 2.5, sla * 0.7))
        entree = aujourd_hui - timedelta(days=jours_etape)
        maj = aujourd_hui - timedelta(days=min(jours_etape, int(rnd.expovariate(1 / 8))))
        statut = "Terminé" if etape.finale else rnd.choice(STATUTS)
        if rnd.random() < 0.03:
            statut = "Abandonné"
        objectif = entree + timedelta(days=rnd.randint(30, 200)) if rnd.random() < 0.7 else None
        lignes.append({
            "Code site": f"{dept}{i:04d}",
            "Nom site": f"SITE_{dept}_{i:04d}",
            "Projet": rnd.choice(PROJETS),
            "Région": region,
            "Département": dept,
            "Chargé d'affaires": rnd.choice(RESPONSABLES),
            "Prestataire": rnd.choice(PRESTATAIRES),
            "Etape workflow": rnd.choice([etape.libelle, *etape.alias]),
            "Statut": statut,
            "Date entrée étape": entree if rnd.random() > 0.03 else None,
            "Date MAJ": maj,
            "Date objectif": objectif,
            "Commentaire": rnd.choice(COMMENTAIRES),
        })
    # Quelques anomalies volontaires pour illustrer les contrôles.
    lignes[3]["Etape workflow"] = "Etape inconnue XYZ"
    lignes[7]["Etape workflow"] = None
    df = pd.DataFrame(lignes)
    for c in ["Date entrée étape", "Date MAJ", "Date objectif"]:
        df[c] = pd.to_datetime(df[c])
    return df


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("nb", nargs="?", type=int, default=250)
    p.add_argument("--sortie", default=str(RACINE / "data/exemple/extraction_fmapp_exemple.xlsx"))
    p.add_argument("--graine", type=int, default=42)
    args = p.parse_args()
    df = generer(args.nb, args.graine)
    sortie = Path(args.sortie)
    sortie.parent.mkdir(parents=True, exist_ok=True)
    if sortie.suffix.lower() == ".csv":
        df.to_csv(sortie, sep=";", index=False, encoding="utf-8-sig", date_format="%d/%m/%Y")
    else:
        df.to_excel(sortie, index=False, sheet_name="Extraction")
    print(f"{len(df)} sites écrits dans {sortie}")


if __name__ == "__main__":
    main()
