"""Connecteur Odoo : les temps sont saisis dans Odoo (feuilles de temps), ACT les lit pour le pilotage.

Lecture seule par défaut. Deux protocoles :
- XML-RPC (/xmlrpc/2) pour Odoo jusqu'à la version 18 (déprécié en 19, retiré en 22) ;
- JSON-2 (POST /json/2/<modèle>/<méthode>, clé API en « bearer ») pour Odoo 19 et suivantes.
« auto » interroge la version du serveur et choisit.

Correspondance avec ACT :
- une ligne de temps Odoo (account.analytic.line rattachée à un projet) = un pointage ;
- le code site Fmapp est extrait du nom du projet (ou de la tâche) par une expression régulière ;
- l'activité ACT est déduite du nom de la tâche puis de la description, par mots-clés ;
- le coût est celui calculé par Odoo sur la ligne de temps (ou le taux horaire de l'employé).
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
import xmlrpc.client
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from .config import DOSSIER_CONFIG, Config, normaliser_texte
from .pointage import typer

VARIABLE_CLE = "ODOO_CLE_API"


class ErreurOdoo(RuntimeError):
    """Problème de connexion, d'authentification ou d'appel à Odoo (message lisible)."""


# --------------------------------------------------------------------------- configuration
def charger_parametres(dossier: Path | str = DOSSIER_CONFIG) -> dict:
    chemin = Path(dossier) / "odoo.yaml"
    if not chemin.exists():
        return {"actif": False}
    with open(chemin, encoding="utf-8") as f:
        return yaml.safe_load(f) or {"actif": False}


def cle_api(secrets: Any = None) -> str | None:
    """Clé API : variable d'environnement ODOO_CLE_API, sinon secrets Streamlit [odoo] cle_api."""
    if os.environ.get(VARIABLE_CLE):
        return os.environ[VARIABLE_CLE]
    try:
        return secrets["odoo"]["cle_api"] if secrets is not None else None
    except (KeyError, TypeError, FileNotFoundError, AttributeError):
        return None
    except Exception:  # st.secrets lève sa propre erreur quand aucun fichier de secrets n'existe
        return None


# --------------------------------------------------------------------------- client
@dataclass
class ClientOdoo:
    url: str
    base: str
    cle: str
    utilisateur: str | None = None
    protocole: str = "auto"
    delai: float = 30.0
    version: tuple = field(default_factory=tuple)
    _uid: int | None = None

    def __post_init__(self):
        self.url = self.url.rstrip("/")
        if not self.cle:
            raise ErreurOdoo(f"Clé API Odoo absente : renseignez la variable d'environnement {VARIABLE_CLE} "
                             "ou [odoo] cle_api dans .streamlit/secrets.toml.")

    # ------------------------------------------------------------------ connexion
    def connecter(self) -> "ClientOdoo":
        if self.protocole not in ("auto", "xmlrpc", "json2"):
            raise ErreurOdoo(f"Protocole inconnu : {self.protocole} (auto, xmlrpc ou json2).")
        if self.protocole in ("auto", "xmlrpc"):
            try:
                info = self._proxy("common").version()
                self.version = tuple(info.get("server_version_info") or ())
            except (OSError, xmlrpc.client.Error) as exc:
                if self.protocole == "xmlrpc":
                    raise ErreurOdoo(f"Odoo injoignable en XML-RPC ({self.url}) : {exc}") from exc
                self.protocole = "json2"  # XML-RPC retiré (Odoo 22+) ou bloqué : on tente JSON-2
            else:
                if self.protocole == "auto":
                    majeure = self.version[0] if self.version and isinstance(self.version[0], int) else 0
                    self.protocole = "json2" if majeure >= 19 else "xmlrpc"
        if self.protocole == "xmlrpc":
            if not self.utilisateur:
                raise ErreurOdoo("XML-RPC : renseignez « utilisateur » (identifiant de connexion) dans config/odoo.yaml.")
            try:
                self._uid = self._proxy("common").authenticate(self.base, self.utilisateur, self.cle, {})
            except (OSError, xmlrpc.client.Error) as exc:
                raise ErreurOdoo(f"Authentification Odoo impossible : {exc}") from exc
            if not self._uid:
                raise ErreurOdoo("Authentification Odoo refusée : vérifiez la base, l'utilisateur et la clé API.")
        else:
            self.appeler("res.users", "context_get")  # vérifie la clé et la base
        return self

    def _proxy(self, service: str):
        return xmlrpc.client.ServerProxy(f"{self.url}/xmlrpc/2/{service}", allow_none=True, use_datetime=False)

    # ------------------------------------------------------------------ appels
    def appeler(self, modele: str, methode: str, **kwargs) -> Any:
        if self.protocole == "xmlrpc":
            try:
                return self._proxy("object").execute_kw(self.base, self._uid, self.cle, modele, methode, [], kwargs)
            except xmlrpc.client.Fault as exc:
                raise ErreurOdoo(f"Odoo a refusé {modele}.{methode} : {exc.faultString.strip().splitlines()[-1]}") from exc
            except (OSError, xmlrpc.client.Error) as exc:
                raise ErreurOdoo(f"Erreur de communication avec Odoo : {exc}") from exc
        requete = urllib.request.Request(
            f"{self.url}/json/2/{modele}/{methode}", data=json.dumps(kwargs).encode(), method="POST",
            headers={"Content-Type": "application/json; charset=utf-8", "Authorization": f"bearer {self.cle}",
                     "X-Odoo-Database": self.base, "User-Agent": "ACT-pilotage"})
        try:
            with urllib.request.urlopen(requete, timeout=self.delai) as rep:
                return json.loads(rep.read() or b"null")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode(errors="replace")
            try:
                detail = json.loads(detail).get("message", detail)
            except ValueError:
                pass
            raise ErreurOdoo(f"Odoo a refusé {modele}.{methode} (HTTP {exc.code}) : {detail[:300]}") from exc
        except OSError as exc:
            raise ErreurOdoo(f"Odoo injoignable ({self.url}) : {exc}") from exc

    def champs(self, modele: str) -> set[str]:
        return set(self.appeler(modele, "fields_get", attributes=["type"]))

    def lire(self, modele: str, domaine: list, champs: list[str], ordre: str | None = None) -> list[dict]:
        kwargs = {"domain": domaine, "fields": champs}
        if ordre:
            kwargs["order"] = ordre
        return self.appeler(modele, "search_read", **kwargs)


def client_depuis_config(param: dict, cle: str | None) -> ClientOdoo:
    manquants = [k for k in ("url", "base") if not param.get(k)]
    if manquants:
        raise ErreurOdoo("config/odoo.yaml incomplet : " + ", ".join(manquants))
    return ClientOdoo(url=param["url"], base=param["base"], cle=cle or "", utilisateur=param.get("utilisateur"),
                      protocole=param.get("protocole", "auto"), delai=float(param.get("delai_secondes", 30))).connecter()


# --------------------------------------------------------------------------- correspondances
def _nom(m2o) -> str | None:
    """Libellé d'un champ many2one Odoo ([id, nom] ou False)."""
    return m2o[1] if isinstance(m2o, (list, tuple)) and len(m2o) > 1 else None


def extraire_site(texte: str | None, motif: str) -> str | None:
    if not texte:
        return None
    m = re.search(motif, str(texte))
    return (m.group(1) if m and m.groups() else m.group(0) if m else None) or None


def deduire_activite(textes: list[str | None], param: dict, interne: bool) -> str:
    """Première activité dont un mot-clé apparaît (mot entier) dans la tâche puis la description."""
    a = param.get("activites") or {}
    for texte in textes:
        cible = f" {normaliser_texte(texte)} "
        if not cible.strip():
            continue
        for code, mots in (a.get("mots_cles") or {}).items():
            if any(re.search(rf"(?<![a-z0-9]){re.escape(normaliser_texte(m))}(?![a-z0-9])", cible) for m in mots or []):
                return str(code)
    return str(a.get("par_defaut_interne" if interne else "par_defaut_site", "REUNION" if interne else "ADMIN_SITE"))


# --------------------------------------------------------------------------- lecture des temps
def lire_temps(client: ClientOdoo, param: dict, depuis: pd.Timestamp | None = None) -> pd.DataFrame:
    """Lignes de temps Odoo au format du journal ACT, avec le coût Odoo (colonne cout_odoo)."""
    s = param.get("sites") or {}
    motif = s.get("motif", r"^\s*([0-9A-Za-z]+)")
    source_site = s.get("source", "projet")
    internes = {normaliser_texte(p) for p in (param.get("projets_internes") or [])}
    domaine: list = [("project_id", "!=", False), ("unit_amount", "!=", 0)]  # Odoo crée des lignes à 0 h à l'installation
    if depuis is not None:
        domaine.append(("date", ">=", pd.Timestamp(depuis).strftime("%Y-%m-%d")))
    disponibles = client.champs("account.analytic.line")
    voulus = ["id", "date", "employee_id", "user_id", "project_id", "task_id", "name", "unit_amount", "amount", "write_date"]
    lignes = client.lire("account.analytic.line", domaine, [c for c in voulus if c in disponibles], ordre="date asc, id asc")

    sortie = []
    for l in lignes:
        projet, tache = _nom(l.get("project_id")), _nom(l.get("task_id"))
        interne = normaliser_texte(projet) in internes
        site = None if interne else extraire_site(tache if source_site == "tache" else projet, motif)
        description = l.get("name") if l.get("name") not in (False, "/") else None
        cout = l.get("amount")
        sortie.append({
            "id": f"odoo-{l['id']}",
            "date": l.get("date"),
            "collaborateur": _nom(l.get("employee_id")) or _nom(l.get("user_id")),
            "activite": deduire_activite([tache, description], param, interne),
            "site_id": site,
            "heures": l.get("unit_amount"),
            "commentaire": description,
            "saisi_le": l.get("write_date") or None,
            "cout_odoo": -float(cout) if isinstance(cout, (int, float)) and cout else None,
            "projet_odoo": projet,
            "tache_odoo": tache,
        })
    df = pd.DataFrame(sortie, columns=["id", "date", "collaborateur", "activite", "site_id", "heures", "commentaire",
                                       "saisi_le", "cout_odoo", "projet_odoo", "tache_odoo"])
    extra = df[["id", "cout_odoo", "projet_odoo", "tache_odoo"]]
    journal = typer(df)
    return journal.merge(extra, on="id", how="left")


def lire_employes(client: ClientOdoo) -> dict[str, tuple[str, float]]:
    """Nom de l'employé -> (poste, coût horaire Odoo). Le champ de coût dépend de la version d'Odoo."""
    disponibles = client.champs("hr.employee")
    champ_cout = next((c for c in ("hourly_cost", "timesheet_cost") if c in disponibles), None)
    champs = ["name"] + [c for c in ("job_title", "job_id") if c in disponibles] + ([champ_cout] if champ_cout else [])
    res = {}
    for e in client.lire("hr.employee", [], champs):
        poste = e.get("job_title") or _nom(e.get("job_id")) or "Autre"
        taux = float(e.get(champ_cout) or 0) if champ_cout else 0.0
        res[e["name"]] = (poste, taux)
    return res


def lire_projets(client: ClientOdoo, param: dict) -> pd.DataFrame:
    s = param.get("sites") or {}
    projets = client.lire("project.project", [], ["id", "name"])
    df = pd.DataFrame(projets, columns=["id", "name"])
    internes = {normaliser_texte(p) for p in (param.get("projets_internes") or [])}
    df["interne"] = df["name"].map(lambda n: normaliser_texte(n) in internes)
    df["site_id"] = df.apply(lambda r: None if r["interne"] else extraire_site(r["name"], s.get("motif", r"^\s*([0-9A-Za-z]+)")),
                             axis=1)
    return df


# --------------------------------------------------------------------------- rapprochement & création
def rapprocher(sites: pd.DataFrame, projets: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Sites Fmapp sans projet Odoo, et projets Odoo dont le code ne correspond à aucun site."""
    codes_sites = set(sites["site_id"].astype(str))
    codes_projets = set(projets["site_id"].dropna().astype(str))
    actifs = sites[~sites["termine"] & ~sites["abandonne"]]
    return {
        "sites_sans_projet": actifs[~actifs["site_id"].astype(str).isin(codes_projets)][
            ["site_id", "site_nom", "projet", "region", "responsable", "etape_libelle"]],
        "projets_sans_site": projets[~projets["interne"] & ~projets["site_id"].astype(str).isin(codes_sites)][["id", "name", "site_id"]],
    }


def creer_projets(client: ClientOdoo, sites: pd.DataFrame, param: dict) -> list[int]:
    """Crée un projet Odoo par site (écriture : seulement si creation_projets.actif vaut true)."""
    c = param.get("creation_projets") or {}
    if not c.get("actif"):
        raise ErreurOdoo("Création de projets désactivée (creation_projets.actif dans config/odoo.yaml).")
    modele = c.get("modele_nom", "{site_id} - {site_nom}")
    valeurs = [{"name": modele.format(**{k: ("" if pd.isna(v) else v) for k, v in s.items()})}
               for _, s in sites.iterrows()]
    if c.get("champs_supplementaires"):
        valeurs = [{**v, **c["champs_supplementaires"]} for v in valeurs]
    if not valeurs:
        return []
    res = client.appeler("project.project", "create", vals_list=valeurs)
    return res if isinstance(res, list) else [res]


def config_avec_odoo(config: Config, employes: dict[str, tuple[str, float]], journal: pd.DataFrame) -> Config:
    """Copie de la config dont les collaborateurs suivis sont les employés Odoo ayant pointé sur la période lue,
    avec leur coût horaire Odoo (à défaut, le taux de leur profil dans gestion.yaml)."""
    import copy
    cfg = copy.deepcopy(config)
    connus = {c["nom"]: c for c in cfg.gestion.get("collaborateurs") or []}
    collaborateurs = []
    for nom in sorted(journal["collaborateur"].dropna().unique()):
        poste, taux = employes.get(nom, (None, 0.0))
        ligne = dict(connus.get(nom) or {"nom": nom, "profil": poste or "Autre"})
        if taux:
            ligne["taux_horaire"] = taux
        collaborateurs.append(ligne)
    cfg.gestion["collaborateurs"] = collaborateurs
    return cfg
