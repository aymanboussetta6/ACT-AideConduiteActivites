"""ACT - Aide à la Conduite d'activités.

Application web branchée sur l'extraction Fmapp.
Lancement : streamlit run app.py
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from act import charger, charger_config
from act import actions, alertes as mod_alertes, gestion, historique, odoo, pointage, reporting
from act.stockage import JournalTemps
from ui_gestion import onglet_gestion, onglet_pointage, onglet_pointage_odoo

st.set_page_config(page_title="ACT - Conduite d'activités", page_icon="📡", layout="wide")

COULEURS_GRAVITE = {"critique": "#C0392B", "haute": "#E67E22", "moyenne": "#F1C40F", "basse": "#95A5A6"}
COULEURS_MOUVEMENT = {"Avancé": "#27AE60", "Recul": "#C0392B", "Nouveau": "#2E86C1",
                      "Disparu": "#7F8C8D", "Statut modifié": "#F39C12", "Inchangé": "#D5D8DC"}


# --------------------------------------------------------------------------- chargement
@st.cache_resource
def config():
    return charger_config()


@st.cache_data(show_spinner="Lecture de l'extraction Fmapp…")
def charger_depuis_chemin(chemin: str, mtime: float):
    return charger(chemin, config())


@st.cache_data(show_spinner="Lecture du fichier importé…")
def charger_depuis_octets(contenu: bytes, nom: str):
    return charger(contenu, config(), nom=nom)


@st.cache_resource
def parametres_odoo() -> dict:
    return odoo.charger_parametres()


def client_odoo() -> odoo.ClientOdoo:
    return odoo.client_depuis_config(parametres_odoo(), odoo.cle_api(st.secrets))


@st.cache_data(show_spinner="Lecture des temps dans Odoo…", ttl=int(parametres_odoo().get("cache_minutes", 5)) * 60)
def lire_odoo(_jeton: int):
    """Temps, employés et projets lus dans Odoo (mis en cache ; _jeton change pour forcer une relecture)."""
    param = parametres_odoo()
    client = client_odoo()
    depuis = pd.Timestamp.now().normalize() - pd.DateOffset(months=int(param.get("historique_mois", 12)))
    temps = odoo.lire_temps(client, param, depuis)
    return temps, odoo.lire_employes(client), odoo.lire_projets(client, param), datetime.now(), client.protocole


def mtime(chemin: Path) -> float:
    try:
        return chemin.stat().st_mtime
    except OSError:
        return 0.0


cfg = config()

with st.sidebar:
    st.title("📡 ACT")
    st.caption("Aide à la Conduite d'activités · extraction Fmapp")
    mode_source = st.radio("Source de l'extraction", ["Fichier surveillé", "Import manuel"],
                           help="« Fichier surveillé » relit automatiquement le fichier dès qu'il change.")
    extraction = None
    if mode_source == "Fichier surveillé":
        chemin_defaut = st.session_state.get("chemin_source", cfg.source.get("chemin", ""))
        chemin_saisi = st.text_input("Chemin du fichier", value=chemin_defaut,
                                     help="Fichier xlsx/csv déposé par l'export Fmapp (partage réseau, OneDrive synchronisé…).")
        st.session_state["chemin_source"] = chemin_saisi
        chemin = cfg.chemin(chemin_saisi) if chemin_saisi else None
        if chemin and chemin.exists():
            extraction = charger_depuis_chemin(str(chemin), mtime(chemin))
            st.session_state["mtime_vu"] = mtime(chemin)
            auto = st.toggle("Rafraîchissement automatique", value=True)
            if auto:
                intervalle = int((cfg.regles.get("rafraichissement") or {}).get("secondes", 30))

                @st.fragment(run_every=intervalle)
                def surveiller():
                    if mtime(chemin) != st.session_state.get("mtime_vu"):
                        st.rerun(scope="app")
                    st.caption(f"🟢 Surveillance active · vérifié à {datetime.now():%H:%M:%S}")

                surveiller()
        elif chemin_saisi:
            st.error("Fichier introuvable.")
    else:
        fichier = st.file_uploader("Extraction Fmapp (xlsx, xls, csv)", type=["xlsx", "xls", "xlsm", "csv"])
        if fichier is not None:
            extraction = charger_depuis_octets(fichier.getvalue(), fichier.name)

if extraction is None:
    st.header("ACT - Aide à la Conduite d'activités")
    st.info("Choisissez une extraction Fmapp dans le panneau de gauche pour commencer.")
    st.stop()

# Historique : photo automatique quand le contenu change.
dossier_hist = cfg.dossier_historique
if (cfg.regles.get("historique") or {}).get("photo_auto", True):
    historique.enregistrer_photo(extraction.sites, extraction.empreinte, dossier_hist)
precedent = historique.photo_precedente(dossier_hist, extraction.empreinte)

sites_tous = extraction.sites

# --------------------------------------------------------------------------- filtres
with st.sidebar:
    st.divider()
    st.subheader("Filtres")

    def options(col):
        return sorted(sites_tous[col].dropna().unique().tolist())

    f_projet = st.multiselect("Projet", options("projet"))
    f_region = st.multiselect("Région", options("region"))
    f_resp = st.multiselect("Responsable", options("responsable"))
    f_presta = st.multiselect("Prestataire", options("prestataire"))
    inclure_termines = st.checkbox("Inclure les sites terminés", value=True)
    derives_en_alerte = st.checkbox("Dérives budget dans les alertes", value=True,
                                    help="Ajoute les sites qui consomment plus d'heures que leur avancement ne le justifie "
                                         "aux alertes et au plan d'actions.")

sites = sites_tous
for col, valeurs in [("projet", f_projet), ("region", f_region), ("responsable", f_resp), ("prestataire", f_presta)]:
    if valeurs:
        sites = sites[sites[col].isin(valeurs)]
if not inclure_termines:
    sites = sites[~sites["termine"]]

alertes = mod_alertes.detecter(sites, cfg, precedent)

# Pointage et contrôle de gestion (la base est relue à chaque affichage : d'autres personnes y saisissent).
param_pt = pointage.parametres(cfg)
param_odoo = parametres_odoo()
source_odoo = bool(param_odoo.get("actif"))
cfg_gestion, base_temps, projets_odoo, erreur_odoo = cfg, None, None, None
if source_odoo:
    try:
        journal, employes_odoo, projets_odoo, lu_le, protocole = lire_odoo(st.session_state.get("odoo_jeton", 0))
        if param_odoo.get("couts", "odoo") != "odoo":
            journal = journal.drop(columns="cout_odoo")
        cfg_gestion = odoo.config_avec_odoo(cfg, employes_odoo, journal)
    except odoo.ErreurOdoo as exc:
        erreur_odoo, journal = str(exc), pointage.journal_vide()
else:
    base_temps = JournalTemps(param_pt["fichier"])
    journal = base_temps.lire()
journal_val = gestion.valoriser(journal, cfg_gestion)
synth_gestion = gestion.synthese_sites(sites, journal_val, cfg_gestion)
if derives_en_alerte and not journal.empty:
    alertes = mod_alertes.fusionner(alertes, gestion.alertes(synth_gestion))
plan = actions.construire_plan(sites, alertes, cfg)
kpi = reporting.indicateurs(sites, alertes)

with st.sidebar:
    st.divider()
    if source_odoo:
        if erreur_odoo:
            st.error("Temps : Odoo injoignable (détail dans l'onglet Pointage).", icon="🔌")
        else:
            st.caption(f"Temps : Odoo ({protocole}) · {len(journal)} lignes · lues à {lu_le:%H:%M}")
        if st.button("🔄 Relire Odoo"):
            st.session_state["odoo_jeton"] = st.session_state.get("odoo_jeton", 0) + 1
            st.rerun()
    else:
        st.caption(f"Temps : journal ACT · {len(journal)} lignes")
    st.caption(f"Source : `{extraction.source}`")
    st.caption(f"Chargée le {extraction.date_chargement:%d/%m/%Y à %H:%M:%S} · {len(extraction.brut)} lignes")
    with st.expander("Contrôle des colonnes"):
        st.write({k: v for k, v in extraction.colonnes_trouvees.items()})
        if extraction.colonnes_manquantes:
            st.warning("Non trouvées : " + ", ".join(extraction.colonnes_manquantes))

for msg in extraction.avertissements:
    st.warning(msg, icon="⚠️")

# --------------------------------------------------------------------------- onglets
onglets = st.tabs(["📊 Tableau de bord", "🚨 Alertes", "✅ Plan d'actions", "📈 Évolution",
                   "⏱️ Pointage", "💶 Contrôle de gestion", "📄 Reporting", "🔎 Sites"])

# ---- Tableau de bord
with onglets[0]:
    c = st.columns(6)
    c[0].metric("Sites suivis", kpi["total"])
    c[1].metric("En cours", kpi["en_cours"])
    c[2].metric("Terminés", kpi["termines"])
    c[3].metric("Bloqués", kpi["bloques"])
    c[4].metric("En alerte", kpi["sites_en_alerte"], f"{kpi['sites_critiques']} critiques", delta_color="inverse")
    c[5].metric("Avancement moyen", f"{kpi['avancement_moyen']:.0f} %")

    rep = reporting.repartition_etapes(sites, cfg)
    g, d = st.columns([3, 2])
    with g:
        st.subheader("Sites par étape du workflow")
        dans_les_delais = (rep["sites"] - rep["hors_delai"] - rep["bloques"]).clip(lower=0)
        fig = go.Figure()
        fig.add_bar(y=rep["etape"], x=dans_les_delais, name="Dans les délais", orientation="h", marker_color="#2E86C1")
        fig.add_bar(y=rep["etape"], x=rep["hors_delai"], name="Hors délai", orientation="h", marker_color="#E67E22")
        fig.add_bar(y=rep["etape"], x=rep["bloques"], name="Bloqués", orientation="h", marker_color="#C0392B")
        fig.update_layout(barmode="stack", height=420, yaxis={"autorange": "reversed"},
                          margin={"l": 10, "r": 10, "t": 10, "b": 10}, legend={"orientation": "h", "y": -0.12})
        st.plotly_chart(fig, use_container_width=True)
        st.caption("« Hors délai » : durée dans l'étape supérieure au SLA. Un site bloqué et hors délai est compté en bloqué et en hors délai.")
    with d:
        st.subheader("Durée moyenne vs SLA (jours)")
        rep_sla = rep[rep["sla_j"].notna()]
        fig = go.Figure()
        fig.add_bar(x=rep_sla["etape"], y=rep_sla["duree_moyenne_j"], name="Durée moyenne", marker_color="#5D6D7E")
        fig.add_scatter(x=rep_sla["etape"], y=rep_sla["sla_j"], name="SLA", mode="markers",
                        marker={"symbol": "line-ew", "size": 28, "line": {"width": 3, "color": "#C0392B"}})
        fig.update_layout(height=420, margin={"l": 10, "r": 10, "t": 10, "b": 10}, legend={"orientation": "h", "y": -0.35})
        st.plotly_chart(fig, use_container_width=True)

    st.subheader("Avancement par région")
    par_region = reporting.synthese_par(sites, alertes, "region")
    st.dataframe(par_region, hide_index=True, use_container_width=True,
                 column_config={"avancement_moyen": st.column_config.ProgressColumn("Avancement moyen", format="%d %%", min_value=0, max_value=100)})

# ---- Alertes
with onglets[1]:
    if alertes.empty:
        st.success("Aucune alerte sur le périmètre sélectionné.")
    else:
        c = st.columns(4)
        for i, grav in enumerate(mod_alertes.GRAVITES):
            c[i].metric(grav.capitalize(), int((alertes["gravite"] == grav).sum()))
        g, d = st.columns(2)
        with g:
            types = alertes.groupby(["type", "gravite"], observed=True).size().reset_index(name="nb")
            fig = px.bar(types, x="nb", y="type", color="gravite", orientation="h",
                         color_discrete_map=COULEURS_GRAVITE, labels={"nb": "Alertes", "type": ""})
            fig.update_layout(height=300, margin={"l": 10, "r": 10, "t": 10, "b": 10})
            st.plotly_chart(fig, use_container_width=True)
        with d:
            par_resp = alertes.assign(responsable=alertes["responsable"].fillna("Non renseigné")).groupby("responsable").size().reset_index(name="nb")
            fig = px.bar(par_resp.sort_values("nb"), x="nb", y="responsable", orientation="h",
                         labels={"nb": "Alertes", "responsable": ""}, color_discrete_sequence=["#5D6D7E"])
            fig.update_layout(height=300, margin={"l": 10, "r": 10, "t": 10, "b": 10})
            st.plotly_chart(fig, use_container_width=True)
        f1, f2 = st.columns(2)
        sel_grav = f1.multiselect("Gravité", mod_alertes.GRAVITES, default=["critique", "haute"])
        sel_type = f2.multiselect("Type", sorted(alertes["type"].unique()))
        vue = alertes[alertes["gravite"].isin(sel_grav or mod_alertes.GRAVITES)]
        if sel_type:
            vue = vue[vue["type"].isin(sel_type)]
        st.dataframe(vue.drop(columns="valeur"), hide_index=True, use_container_width=True, height=480)

# ---- Plan d'actions
with onglets[2]:
    if plan.empty:
        st.success("Aucun site en cours sur le périmètre.")
    else:
        c = st.columns(4)
        for i, p in enumerate(["P1 - Critique", "P2 - Haute", "P3 - Moyenne", "P4 - Normale"]):
            c[i].metric(p, int((plan["priorite"] == p).sum()))
        f1, f2 = st.columns(2)
        sel_prio = f1.multiselect("Priorité", sorted(plan["priorite"].unique()), default=["P1 - Critique", "P2 - Haute"])
        porteurs = sorted(plan["porteur"].dropna().unique())
        sel_porteur = f2.multiselect("Porteur", porteurs)
        vue = plan[plan["priorite"].isin(sel_prio or plan["priorite"].unique())]
        if sel_porteur:
            vue = vue[vue["porteur"].isin(sel_porteur)]
        st.dataframe(
            vue.drop(columns="score"), hide_index=True, use_container_width=True, height=520,
            column_config={
                "echeance": st.column_config.DateColumn("Échéance", format="DD/MM/YYYY"),
                "jours_restants": st.column_config.NumberColumn("J restants", help="Négatif = en retard"),
                "motifs": st.column_config.TextColumn("Motifs", width="large"),
                "action": st.column_config.TextColumn("Prochaine action", width="large"),
            },
        )
        st.download_button("⬇️ Exporter le plan d'actions (CSV)",
                           vue.drop(columns="score").to_csv(index=False, sep=";").encode("utf-8-sig"),
                           file_name=f"plan_actions_{datetime.now():%Y%m%d}.csv", mime="text/csv")

# ---- Évolution
with onglets[3]:
    photos = historique.lister_photos(dossier_hist)
    autres = [p for p in photos if not p.stem.endswith(extraction.empreinte)]
    if not autres:
        st.info("Pas encore de photo antérieure : l'évolution s'affichera dès que l'extraction aura changé "
                "(une photo est enregistrée automatiquement à chaque nouvelle version).")
    else:
        choix = st.selectbox("Comparer avec la photo du", list(reversed(autres)),
                             format_func=lambda p: historique.date_photo(p).strftime("%d/%m/%Y %H:%M:%S"))
        evo = historique.comparer(sites, historique.lire_photo(choix))
        compte = evo["mouvement"].value_counts()
        c = st.columns(5)
        for i, m in enumerate(["Avancé", "Recul", "Nouveau", "Disparu", "Statut modifié"]):
            c[i].metric(m, int(compte.get(m, 0)))
        flux = evo[evo["mouvement"] == "Avancé"].groupby("etape_libelle").size().reset_index(name="sites")
        if not flux.empty:
            st.subheader("Sites ayant avancé, par étape atteinte")
            fig = px.bar(flux, x="etape_libelle", y="sites", labels={"etape_libelle": ""}, color_discrete_sequence=["#27AE60"])
            fig.update_layout(height=300, margin={"l": 10, "r": 10, "t": 10, "b": 10})
            st.plotly_chart(fig, use_container_width=True)
        st.dataframe(evo[evo["mouvement"] != "Inchangé"], hide_index=True, use_container_width=True)
        st.session_state["evolution"] = evo
    st.caption(f"{len(photos)} photo(s) dans `{dossier_hist}`")

# ---- Pointage
with onglets[4]:
    if source_odoo:
        def creer_projets(selection):
            ids = odoo.creer_projets(client_odoo(), selection, param_odoo)
            lire_odoo.clear()
            return ids

        onglet_pointage_odoo(cfg_gestion, param_odoo, journal, sites_tous, projets_odoo, erreur_odoo, creer_projets)
    else:
        onglet_pointage(cfg, base_temps, journal, sites_tous)

# ---- Contrôle de gestion
with onglets[5]:
    onglet_gestion(cfg_gestion, journal_val, synth_gestion)

# ---- Reporting
with onglets[6]:
    st.subheader("Rapport d'avancement")
    st.write("Le rapport Excel contient : synthèse, répartition par étape, par région, par responsable, "
             "plan d'actions, alertes, évolution depuis la dernière photo et liste détaillée des sites "
             "(avec les filtres actuellement appliqués), ainsi que le contrôle de gestion et le journal des temps "
             "quand des pointages existent.")
    evo = st.session_state.get("evolution")
    if evo is None and precedent is not None:
        evo = historique.comparer(sites, precedent)
    extra = gestion.feuilles(synth_gestion, journal_val) if not journal.empty else None
    contenu = reporting.export_excel(sites, alertes, plan, cfg, evo, source=extraction.source, extra=extra)
    st.download_button("⬇️ Télécharger le rapport Excel", contenu,
                       file_name=f"ACT_reporting_{datetime.now():%Y%m%d_%H%M}.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", type="primary")
    st.divider()
    st.subheader("Synthèse par responsable")
    st.dataframe(reporting.synthese_par(sites, alertes, "responsable"), hide_index=True, use_container_width=True)

# ---- Sites
with onglets[7]:
    recherche = st.text_input("Rechercher un site (code ou nom)")
    vue = sites
    if recherche:
        r = recherche.lower()
        vue = vue[vue["site_id"].str.lower().str.contains(r, na=False) | vue["site_nom"].str.lower().str.contains(r, na=False)]
    colonnes = ["site_id", "site_nom", "projet", "region", "responsable", "prestataire", "etape_libelle", "statut",
                "avancement_pct", "jours_dans_etape", "sla_jours", "jours_sans_maj", "date_objectif", "commentaire"]
    st.dataframe(vue[colonnes], hide_index=True, use_container_width=True, height=560,
                 column_config={"avancement_pct": st.column_config.ProgressColumn("Avancement", format="%d %%", min_value=0, max_value=100),
                                "date_objectif": st.column_config.DateColumn("Date objectif", format="DD/MM/YYYY")})
