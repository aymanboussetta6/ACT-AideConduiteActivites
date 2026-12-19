import os

import pandas as pd
import pytest

from act import charger_config, gestion, odoo, pointage
from act.loader import normaliser

from . import odoo_factice as f

# Le faux serveur est local : il ne doit pas passer par un éventuel proxy HTTP.
for _var in ("NO_PROXY", "no_proxy"):
    os.environ[_var] = ",".join(filter(None, [os.environ.get(_var), "127.0.0.1", "localhost"]))


@pytest.fixture(scope="module")
def cfg():
    return charger_config()


@pytest.fixture(scope="module")
def param():
    return odoo.charger_parametres()


@pytest.fixture(params=[17, 19, 22], ids=["odoo17-xmlrpc", "odoo19-json2", "odoo22-sans-xmlrpc"])
def serveur(request):
    url, donnees, srv = f.demarrer(request.param)
    yield url, donnees
    srv.shutdown()


def connecter(url, param, **autres):
    return odoo.client_depuis_config({**param, "url": url, "base": f.BASE, "utilisateur": f.LOGIN, **autres}, f.CLE)


def test_lecture_temps(serveur, param):
    url, srv = serveur
    client = connecter(url, param)
    assert client.protocole == ("xmlrpc" if srv.version < 19 else "json2")
    j = odoo.lire_temps(client, param, pd.Timestamp("2026-01-01")).set_index("id")
    assert list(j.index) == ["odoo-1", "odoo-2", "odoo-3", "odoo-4"]       # sans projet ou trop ancien : exclu
    assert j.loc["odoo-1", ["site_id", "activite", "collaborateur"]].tolist() == ["010001", "VT", "Youssef"]
    assert j.loc["odoo-2", "activite"] == "DEPL"                           # déduite de la description
    assert j.loc["odoo-4", "activite"] == "SUIVI"                          # la tâche prime sur la description
    assert pd.isna(j.loc["odoo-3", "site_id"]) and j.loc["odoo-3", "activite"] == "ABSENCE"   # projet interne
    assert j.loc["odoo-1", "cout_odoo"] == 144 and pd.isna(j.loc["odoo-1", "commentaire"])    # « / » = vide
    assert odoo.lire_employes(client)["Youssef"] == ("Conducteur de travaux", 48.0)
    assert {a[0] for a in srv.appels} == {client.protocole}


def test_erreurs_connexion(param):
    url, srv, s = f.demarrer(19)
    try:
        with pytest.raises(odoo.ErreurOdoo, match="Clé API"):
            odoo.client_depuis_config({**param, "url": url, "base": f.BASE}, None)
        with pytest.raises(odoo.ErreurOdoo, match="HTTP 401"):
            odoo.client_depuis_config({**param, "url": url, "base": f.BASE}, "mauvaise-cle")
        with pytest.raises(odoo.ErreurOdoo, match="refusée"):
            connecter(url, param, protocole="xmlrpc", utilisateur="intrus")
        with pytest.raises(odoo.ErreurOdoo, match="incomplet"):
            odoo.client_depuis_config({**param, "url": None}, f.CLE)
    finally:
        s.shutdown()
    with pytest.raises(odoo.ErreurOdoo):
        odoo.client_depuis_config({**param, "url": "http://127.0.0.1:9", "base": f.BASE, "delai_secondes": 2}, f.CLE)


def test_correspondances(param):
    assert odoo.extraire_site("  750012 - SITE_75_0012", r"^\s*([0-9A-Za-z]+)") == "750012"
    assert odoo.extraire_site("Chantier [930181]", r"\[(\w+)\]") == "930181"
    assert odoo.extraire_site(None, r"(\w+)") is None
    assert odoo.deduire_activite(["Réunion d'équipe"], param, interne=True) == "REUNION"
    assert odoo.deduire_activite(["Etude APD toiture"], param, interne=False) == "ETUDE"
    assert odoo.deduire_activite(["Avtomatika"], param, interne=False) == "ADMIN_SITE"   # « vt » : mot entier seulement
    assert odoo.deduire_activite([None, ""], param, interne=True) == "REUNION"


def test_gestion_avec_couts_odoo(cfg, param):
    url, srv, s = f.demarrer(17)
    try:
        client = connecter(url, param)
        journal = odoo.lire_temps(client, param, pd.Timestamp("2026-01-01"))
        c = odoo.config_avec_odoo(cfg, odoo.lire_employes(client), journal)
        projets = odoo.lire_projets(client, param)
    finally:
        s.shutdown()
    assert {x["nom"] for x in c.gestion["collaborateurs"]} == {"Youssef", "Mokhtar"}   # seuls ceux qui pointent
    jv = gestion.valoriser(journal, c).set_index("id")
    assert jv.loc["odoo-1", "cout"] == 144 and jv.loc["odoo-1", "taux_horaire"] == 48
    assert jv.loc["odoo-3", "cout"] == 7 * 35           # coût Odoo nul (congé) : taux de l'employé
    assert set(pointage.taux_saisie(journal, c, pd.Timestamp("2026-11-02").date(),
                                    pd.Timestamp("2026-11-06").date())["collaborateur"]) == {"Youssef", "Mokhtar"}

    sites = normaliser(pd.DataFrame({"Code site": ["010001", "750002"], "Nom site": ["A", "B"],
                                     "Etape workflow": ["VT", "Travaux"], "Statut": ["En cours", "En cours"]}), cfg)[0]
    r = odoo.rapprocher(sites, projets)
    assert r["sites_sans_projet"]["site_id"].tolist() == ["750002"]
    assert set(r["projets_sans_site"]["name"]) == {"S2 Travaux toit", "XYZ999 - Site inconnu"}


def test_creation_projets(cfg, param):
    url, srv, s = f.demarrer(19)
    try:
        client = connecter(url, param)
        sites = pd.DataFrame({"site_id": ["750002"], "site_nom": ["SITE_75_0002"]})
        with pytest.raises(odoo.ErreurOdoo, match="désactivée"):
            odoo.creer_projets(client, sites, param)
        ids = odoo.creer_projets(client, sites, {**param, "creation_projets": {"actif": True}})
    finally:
        s.shutdown()
    assert len(ids) == 1
    assert srv.donnees["project.project"][-1]["name"] == "750002 - SITE_75_0002"


def test_cle_api(monkeypatch):
    monkeypatch.delenv(odoo.VARIABLE_CLE, raising=False)
    assert odoo.cle_api({"odoo": {"cle_api": "abc"}}) == "abc"
    assert odoo.cle_api({}) is None and odoo.cle_api(None) is None
    monkeypatch.setenv(odoo.VARIABLE_CLE, "env")
    assert odoo.cle_api({"odoo": {"cle_api": "abc"}}) == "env"
