"""Faux serveur Odoo (XML-RPC + JSON-2) pour tester le connecteur sans instance réelle."""
from __future__ import annotations

import json
import threading
import xmlrpc.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

CLE = "cle-de-test"
BASE = "pjtelecom"
LOGIN = "api@pj.test"

# Champs many2one : modèle cible.
RELATIONS = {"employee_id": "hr.employee", "project_id": "project.project", "task_id": "project.task",
             "user_id": "res.users", "job_id": "hr.job"}


def donnees_initiales() -> dict:
    return {
        "hr.employee": [
            {"id": 1, "name": "Youssef", "job_title": "Conducteur de travaux", "hourly_cost": 48.0},
            {"id": 2, "name": "Mokhtar", "job_title": "Technicien", "hourly_cost": 35.0},
            {"id": 3, "name": "Comptable", "job_title": "Administratif", "hourly_cost": 40.0},
        ],
        "project.project": [
            {"id": 10, "name": "010001 - SITE_01_0001"},
            {"id": 11, "name": "S2 Travaux toit"},
            {"id": 12, "name": "Interne"},
            {"id": 13, "name": "XYZ999 - Site inconnu"},
        ],
        "project.task": [
            {"id": 100, "name": "Visite technique"},
            {"id": 101, "name": "Suivi chantier"},
            {"id": 102, "name": "Congés"},
        ],
        "res.users": [],
        "account.analytic.line": [
            {"id": 1, "date": "2026-11-02", "employee_id": 1, "project_id": 10, "task_id": 100, "name": "/",
             "unit_amount": 3.0, "amount": -144.0, "write_date": "2026-11-02 18:00:00"},
            {"id": 2, "date": "2026-11-03", "employee_id": 2, "project_id": 11, "task_id": False,
             "name": "Déplacement sur site", "unit_amount": 2.5, "amount": -87.5, "write_date": "2026-11-03 18:00:00"},
            {"id": 3, "date": "2026-11-04", "employee_id": 2, "project_id": 12, "task_id": 102, "name": "/",
             "unit_amount": 7.0, "amount": 0.0, "write_date": "2026-11-04 18:00:00"},
            {"id": 4, "date": "2026-11-05", "employee_id": 1, "project_id": 11, "task_id": 101, "name": "Levée réserves",
             "unit_amount": 4.0, "amount": -192.0, "write_date": "2026-11-05 18:00:00"},
            {"id": 5, "date": "2025-01-10", "employee_id": 1, "project_id": 10, "task_id": 100, "name": "/",
             "unit_amount": 1.0, "amount": -40.0, "write_date": "2025-01-10 18:00:00"},
            {"id": 7, "date": "2026-11-06", "employee_id": 3, "project_id": 12, "task_id": 102, "name": "Analysis",
             "unit_amount": 0.0, "amount": 0.0, "write_date": "2026-11-06 18:00:00"},
            {"id": 6, "date": "2026-11-06", "employee_id": False, "project_id": False, "task_id": False,
             "name": "Écriture analytique comptable", "unit_amount": 0.0, "amount": -500.0, "write_date": False},
        ],
    }


class Odoo:
    def __init__(self, version: int):
        self.version = version
        self.donnees = donnees_initiales()
        self.appels: list[tuple[str, str, str]] = []

    def _nom(self, modele: str, ident) -> list | bool:
        if not ident:
            return False
        rec = next((r for r in self.donnees.get(modele, []) if r["id"] == ident), None)
        return [ident, rec["name"]] if rec else False

    def _filtre(self, rec: dict, domaine: list) -> bool:
        for champ, op, val in domaine:
            v = rec.get(champ, False)
            ok = {"=": v == val, "!=": v != val, ">=": v is not False and v >= val, "<=": v is not False and v <= val,
                  "in": v in (val or [])}[op]
            if not ok:
                return False
        return True

    def executer(self, protocole: str, modele: str, methode: str, kwargs: dict):
        self.appels.append((protocole, modele, methode))
        enregistrements = self.donnees.setdefault(modele, [])
        if methode == "context_get":
            return {"lang": "fr_FR", "tz": "Europe/Paris"}
        if methode == "fields_get":
            champs = set().union(*(r.keys() for r in enregistrements)) if enregistrements else {"id", "name"}
            return {c: {"type": "char"} for c in champs}
        if methode == "search_read":
            res = []
            for r in enregistrements:
                if self._filtre(r, [tuple(d) for d in kwargs.get("domain", [])]):
                    res.append({c: (self._nom(RELATIONS[c], r.get(c)) if c in RELATIONS else r.get(c, False))
                                for c in kwargs.get("fields") or r.keys()})
            return res
        if methode == "create":
            ids = []
            for vals in kwargs["vals_list"]:
                ident = max([r["id"] for r in enregistrements] or [0]) + 1
                enregistrements.append({"id": ident, **vals})
                ids.append(ident)
            return ids
        raise ValueError(f"Méthode non simulée : {methode}")


def demarrer(version: int = 17) -> tuple[str, Odoo, ThreadingHTTPServer]:
    odoo = Odoo(version)

    class Gestionnaire(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _repondre(self, code: int, corps: bytes, type_: str):
            self.send_response(code)
            self.send_header("Content-Type", type_)
            self.send_header("Content-Length", str(len(corps)))
            self.end_headers()
            self.wfile.write(corps)

        def do_POST(self):
            corps = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            if self.path.startswith("/xmlrpc/2/"):
                if odoo.version >= 22:
                    return self._repondre(404, b"Not Found", "text/plain")
                params, methode = xmlrpc.client.loads(corps)
                try:
                    if self.path.endswith("/common"):
                        if methode == "version":
                            res = {"server_version_info": [odoo.version, 0, 0, "final", 0, ""]}
                        else:  # authenticate
                            base, login, cle, _ = params
                            res = 2 if (base, login, cle) == (BASE, LOGIN, CLE) else False
                    else:
                        base, uid, cle, modele, meth, args, kwargs = params
                        if cle != CLE:
                            raise PermissionError("Access Denied")
                        res = odoo.executer("xmlrpc", modele, meth, kwargs)
                    sortie = xmlrpc.client.dumps((res,), methodresponse=True, allow_none=True)
                except Exception as exc:
                    sortie = xmlrpc.client.dumps(xmlrpc.client.Fault(1, f"Traceback\n{exc}"))
                return self._repondre(200, sortie.encode(), "text/xml")
            if self.path.startswith("/json/2/") and odoo.version >= 19:
                if self.headers.get("Authorization") != f"bearer {CLE}" or self.headers.get("X-Odoo-Database") != BASE:
                    return self._repondre(401, json.dumps({"message": "Invalid apikey"}).encode(), "application/json")
                _, _, _, modele, methode = self.path.split("/", 4)
                res = odoo.executer("json2", modele, methode, json.loads(corps or b"{}"))
                return self._repondre(200, json.dumps(res).encode(), "application/json")
            return self._repondre(404, b"Not Found", "text/plain")

    serveur = ThreadingHTTPServer(("127.0.0.1", 0), Gestionnaire)
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{serveur.server_address[1]}", odoo, serveur
