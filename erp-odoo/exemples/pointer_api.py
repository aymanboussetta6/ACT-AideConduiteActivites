"""Exemple : pointer des heures dans Odoo depuis une application, par l'API JSON-2 (Odoo 19+).

Sans dépendance (bibliothèque standard Python). La clé API vient de la variable ODOO_CLE_API
(./creer_cle_api.sh la génère) ; ne jamais l'écrire dans le code.

  export ODOO_URL=https://erp.exemple.fr ODOO_BASE=erp ODOO_CLE_API=...
  python pointer_api.py pointer --employe "Youssef" --projet 750012 --tache "Visite technique" --heures 2.5 \
                               --description "VT toiture"
  python pointer_api.py lister --date 2026-12-19

Chaque appel est un POST sur /json/2/<modèle>/<méthode> avec les paramètres nommés de la méthode en JSON,
la clé en en-tête « Authorization: bearer <clé> » et la base en « X-Odoo-Database ».
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import date


class Odoo:
    def __init__(self, url: str, base: str, cle: str):
        self.url, self.base, self.cle = url.rstrip("/"), base, cle

    def appeler(self, modele: str, methode: str, **params):
        requete = urllib.request.Request(
            f"{self.url}/json/2/{modele}/{methode}", data=json.dumps(params).encode(), method="POST",
            headers={"Content-Type": "application/json", "Authorization": f"bearer {self.cle}",
                     "X-Odoo-Database": self.base})
        try:
            with urllib.request.urlopen(requete, timeout=30) as reponse:
                return json.loads(reponse.read() or b"null")
        except urllib.error.HTTPError as exc:
            message = exc.read().decode(errors="replace")
            try:
                message = json.loads(message).get("message", message)
            except ValueError:
                pass
            raise SystemExit(f"Odoo a refusé {modele}.{methode} (HTTP {exc.code}) : {message[:500]}") from None

    def un(self, modele: str, domaine: list, champs=("id", "name")) -> dict:
        res = self.appeler(modele, "search_read", domain=domaine, fields=list(champs), limit=2)
        if len(res) != 1:
            raise SystemExit(f"{modele} : {len(res)} résultat(s) pour {domaine} (1 attendu).")
        return res[0]


def pointer(odoo: Odoo, a) -> None:
    employe = odoo.un("hr.employee", [["name", "=", a.employe]])
    # Projet du site : son nom commence par le code site (convention « 750012 - SITE_75_0012 »).
    projet = odoo.un("project.project", [["name", "=like", f"{a.projet}%"]])
    ligne = {"date": a.date, "employee_id": employe["id"], "project_id": projet["id"],
             "unit_amount": a.heures, "name": a.description or "/"}
    if a.tache:
        ligne["task_id"] = odoo.un("project.task", [["project_id", "=", projet["id"]], ["name", "=", a.tache]])["id"]
    ids = odoo.appeler("account.analytic.line", "create", vals_list=[ligne])
    print(f"✔ {a.heures:g} h pointées pour {employe['name']} sur « {projet['name']} » le {a.date} (ligne {ids[0]})")


def lister(odoo: Odoo, a) -> None:
    lignes = odoo.appeler("account.analytic.line", "search_read",
                          domain=[["date", "=", a.date], ["project_id", "!=", False]],
                          fields=["employee_id", "project_id", "task_id", "unit_amount", "amount", "name"],
                          order="employee_id, id")
    for l in lignes:
        tache = l["task_id"][1] if l["task_id"] else "-"
        print(f"{l['employee_id'][1]:<20} {l['project_id'][1]:<30} {tache:<20} {l['unit_amount']:>5g} h "
              f"{-l['amount']:>8.2f} €  {l['name']}")
    print(f"{len(lignes)} ligne(s), {sum(l['unit_amount'] for l in lignes):g} h")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sous = p.add_subparsers(dest="action", required=True)
    pt = sous.add_parser("pointer", help="enregistrer des heures")
    pt.add_argument("--employe", required=True)
    pt.add_argument("--projet", required=True, help="code site (début du nom du projet)")
    pt.add_argument("--tache")
    pt.add_argument("--heures", type=float, required=True)
    pt.add_argument("--date", default=date.today().isoformat())
    pt.add_argument("--description")
    ls = sous.add_parser("lister", help="afficher les heures d'une journée")
    ls.add_argument("--date", default=date.today().isoformat())
    a = p.parse_args()
    manquant = [v for v in ("ODOO_URL", "ODOO_BASE", "ODOO_CLE_API") if not os.environ.get(v)]
    if manquant:
        sys.exit("Variables manquantes : " + ", ".join(manquant))
    odoo = Odoo(os.environ["ODOO_URL"], os.environ["ODOO_BASE"], os.environ["ODOO_CLE_API"])
    {"pointer": pointer, "lister": lister}[a.action](odoo, a)


if __name__ == "__main__":
    main()
