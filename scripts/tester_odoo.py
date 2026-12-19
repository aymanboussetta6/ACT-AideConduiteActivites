"""Diagnostic de la connexion Odoo, à lancer avant d'activer le mode Odoo (config/odoo.yaml).

Usage : ODOO_CLE_API=... python scripts/tester_odoo.py [--mois 3]
Lecture seule : affiche la version et le protocole, puis comment ACT interprète les temps et projets Odoo
(codes site reconnus, activités déduites, projets sans site). Rien n'est écrit dans Odoo.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from act import charger, charger_config, odoo  # noqa: E402


def main() -> int:
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--mois", type=int, default=3, help="profondeur de lecture des temps (mois)")
    args = a.parse_args()
    param = odoo.charger_parametres()
    try:
        client = odoo.client_depuis_config(param, odoo.cle_api())
        print(f"✔ Connecté à {client.url} (base {client.base}) · version {client.version or '?'} · protocole {client.protocole}")
        depuis = pd.Timestamp.now().normalize() - pd.DateOffset(months=args.mois)
        temps = odoo.lire_temps(client, param, depuis)
        employes = odoo.lire_employes(client)
        projets = odoo.lire_projets(client, param)
    except odoo.ErreurOdoo as exc:
        print(f"✘ {exc}")
        return 1
    print(f"\n{len(temps)} ligne(s) de temps depuis le {depuis:%d/%m/%Y} · {temps['heures'].sum():g} h · "
          f"{temps['collaborateur'].nunique()} collaborateur(s)")
    sans_cout = [n for n, (_, t) in employes.items() if not t and n in set(temps["collaborateur"])]
    if sans_cout:
        print("⚠ Employés sans coût horaire dans Odoo (taux du profil de gestion.yaml utilisé) : " + ", ".join(sans_cout))
    print("\nActivités déduites :")
    print(temps.groupby("activite")["heures"].sum().sort_values(ascending=False).to_string())
    print(f"\nProjets Odoo : {len(projets)} dont {int(projets['interne'].sum())} interne(s)")
    print(projets.head(15).to_string(index=False))
    try:
        cfg = charger_config()
        sites = charger(cfg.source["chemin"], cfg).sites
    except Exception as exc:  # extraction absente : le diagnostic Odoo reste utile
        print(f"\n(extraction Fmapp non lue : {exc})")
        return 0
    r = odoo.rapprocher(sites, projets)
    print(f"\nProjets sans site Fmapp reconnu : {len(r['projets_sans_site'])}")
    print(r["projets_sans_site"].head(20).to_string(index=False))
    print(f"\nSites Fmapp en cours sans projet Odoo : {len(r['sites_sans_projet'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
