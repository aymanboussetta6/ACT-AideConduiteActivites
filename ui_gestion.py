"""Onglets Streamlit « Pointage » et « Contrôle de gestion » (appelés par app.py)."""
from __future__ import annotations

from datetime import date, datetime, timedelta

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from act import gestion, odoo, pointage
from act.config import Config
from act.stockage import JournalTemps, PeriodeCloturee

COULEURS_STATUT = {"Budget dépassé": "#C0392B", "Dérive critique": "#E67E22", "Dérive": "#F1C40F",
                   "Dans le budget": "#27AE60", "Non démarré": "#D5D8DC", "Terminé": "#2E86C1", "Abandonné": "#7F8C8D"}
JOURS = ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"]
MARGES = {"l": 10, "r": 10, "t": 10, "b": 10}
LIBELLES = {
    "site_id": "Code site", "site_nom": "Nom site", "projet": "Projet", "region": "Région", "responsable": "Responsable",
    "etape_libelle": "Étape", "statut_gestion": "Statut gestion", "budget_heures": "Budget h",
    "heures_realisees": "Réalisé h", "heures_acquises": "Acquis h", "atterrissage_heures": "Atterrissage h",
    "sites": "Sites", "sites_en_derive": "Sites en dérive", "collaborateur": "Collaborateur", "profil": "Profil",
    "heures": "Heures", "heures_sites": "Heures sites", "sites_distincts": "Sites distincts",
    "activite_libelle": "Activité", "jours_ouvres": "Jours ouvrés", "heures_attendues": "Heures attendues",
    "heures_pointees": "Heures pointées", "heures_sur_sites": "Heures sur sites", "jours_non_pointes": "Jours non pointés",
    "jours_incomplets": "Jours incomplets", "date": "Date", "type": "Contrôle", "gravite": "Gravité",
}
EUROS = st.column_config.NumberColumn
COLONNES_COMMUNES = {
    "ecart_pct": st.column_config.NumberColumn("Écart %", format="%+d %%"),
    "ecart_heures": st.column_config.NumberColumn("Écart h", format="%+.1f"),
    "marge_pct": st.column_config.NumberColumn("Marge %", format="%.1f %%"),
    "cout": EUROS("Coût", format="%.0f €"),
    "cout_realise": EUROS("Coût réalisé", format="%.0f €"),
    "budget_cout": EUROS("Budget €", format="%.0f €"),
    "atterrissage_cout": EUROS("Coût atterrissage", format="%.0f €"),
    "prix_vente": EUROS("Prix de vente", format="%.0f €"),
    "marge_prevue": EUROS("Marge prévue", format="%.0f €"),
}


def _colonnes(df: pd.DataFrame, **specifiques) -> dict:
    """Intitulés lisibles pour toutes les colonnes, formats spécifiques en plus."""
    cfg = {c: LIBELLES[c] for c in df.columns if c in LIBELLES}
    cfg.update({c: v for c, v in COLONNES_COMMUNES.items() if c in df.columns})
    cfg.update(specifiques)
    return cfg


def _euros(v: float) -> str:
    return f"{v:,.0f} €".replace(",", " ")


def _heures(v: float) -> str:
    return f"{v:,.0f} h".replace(",", " ")


def _periode(label: str, key: str) -> tuple[date, date]:
    debut, fin = pointage.periode_mois()
    val = st.date_input(label, value=(debut, fin), format="DD/MM/YYYY", key=key)
    if isinstance(val, (list, tuple)):
        return (val[0], val[1]) if len(val) == 2 else (val[0], val[0])
    return val, val


def _noms(cfg: Config, journal: pd.DataFrame) -> list[str]:
    return list(dict.fromkeys(pointage.collaborateurs(cfg) + sorted(journal["collaborateur"].dropna().unique())))


def _succes(message: str, cle: str = "pt_message") -> None:
    """Affiche le message après le rechargement de la page (qui relit la base)."""
    st.session_state[cle] = message
    st.rerun()


def _libelle_mois(mois: str) -> str:
    return pd.Period(mois).strftime("%m/%Y")


# =========================================================================== Pointage
def onglet_pointage(cfg: Config, base: JournalTemps, journal: pd.DataFrame, sites: pd.DataFrame) -> None:
    p = pointage.parametres(cfg)
    clos = base.mois_clotures()
    acts = pointage.activites(cfg)
    libelle_act = dict(zip(acts["code"], acts["libelle"]))
    noms = _noms(cfg, journal)
    libelle_site = dict(zip(sites["site_id"].astype(str),
                            sites["site_id"].astype(str) + " · " + sites["site_nom"].fillna("").astype(str)))

    if msg := st.session_state.pop("pt_message", None):
        st.success(msg, icon="✅")
    if journal.empty:
        st.info(f"Le journal des temps est vide (`{base.chemin}`).")
        exemple = cfg.chemin("data/exemple/pointages_exemple.csv")
        if exemple.exists() and st.button("Charger les pointages d'exemple (données fictives)"):
            base.inserer(pointage.lire_journal(exemple))
            _succes("Pointages d'exemple chargés.")

    saisie, journal_tab, controles, import_tab, cloture_tab = st.tabs(
        ["✏️ Saisie", "📒 Journal", "🔍 Contrôles", "📥 Import", "🔒 Clôture"])

    # ------------------------------------------------------------------ saisie
    with saisie:
        with st.form("pt_saisie"):
            c = st.columns([2, 1.3, 2])
            collab = c[0].selectbox("Collaborateur", noms, key="pt_collab")
            jour = c[1].date_input("Date", value=date.today(), format="DD/MM/YYYY", key="pt_date")
            activite = c[2].selectbox("Activité", acts["code"].tolist(), format_func=lambda a: libelle_act.get(a, a),
                                      key="pt_activite")
            c = st.columns([3, 1, 3])
            site = c[0].selectbox("Site", list(libelle_site), index=None, format_func=libelle_site.get,
                                  placeholder="Rechercher un code ou un nom de site…",
                                  help="Obligatoire pour une activité sur site, vide pour une activité interne.")
            heures = c[1].number_input("Heures", min_value=p["pas_heures"], max_value=24.0, value=1.0, step=p["pas_heures"])
            commentaire = c[2].text_input("Commentaire")
            valide = st.form_submit_button("Ajouter le pointage", type="primary")
        if valide:
            ligne = {"date": jour, "collaborateur": collab, "activite": activite, "site_id": site,
                     "heures": heures, "commentaire": commentaire or None}
            if erreurs := pointage.valider(pd.DataFrame([ligne]), cfg):
                for e in erreurs:
                    e = e.replace("Ligne 1 : ", "")
                    st.error(e[:1].upper() + e[1:])
            else:
                try:
                    base.inserer([ligne])
                except PeriodeCloturee as exc:
                    st.error(str(exc))
                else:
                    _succes(f"{heures:g} h ajoutées pour {collab} le {jour:%d/%m/%Y}.")

        # Semaine du collaborateur
        collab = st.session_state.get("pt_collab") or (noms[0] if noms else None)
        jour = st.session_state.get("pt_date") or date.today()
        lundi = jour - timedelta(days=jour.weekday())
        semaine = [lundi + timedelta(days=i) for i in range(7)]
        st.subheader(f"Semaine du {lundi:%d/%m/%Y} · {collab}")
        js = journal[(journal["collaborateur"] == collab) & journal["date"].between(pd.Timestamp(lundi), pd.Timestamp(semaine[-1]))]
        if js.empty:
            st.caption("Aucun pointage cette semaine.")
        else:
            js = js.assign(ligne=js["activite"].map(lambda a: libelle_act.get(a, a)) + js["site_id"].map(
                lambda s: f" · {libelle_site.get(s, s)}" if pd.notna(s) else "").fillna(""),
                jour=js["date"].dt.weekday.map(lambda i: f"{JOURS[i]} {semaine[i]:%d/%m}"))
            grille = js.pivot_table(index="ligne", columns="jour", values="heures", aggfunc="sum")
            ordre = [f"{JOURS[i]} {d:%d/%m}" for i, d in enumerate(semaine)]
            grille = grille.reindex(columns=[o for o in ordre if o in grille.columns or semaine[ordre.index(o)].weekday() < 5])
            grille.loc["Total"] = grille.sum()
            grille["Total"] = grille.sum(axis=1)
            grille = grille.astype(float).map(lambda v: "" if pd.isna(v) or v == 0 else f"{v:g}")
            st.dataframe(grille.rename_axis("Activité · site"), use_container_width=True)
            total = float(js["heures"].sum())
            attendu = len(pointage.jours_ouvres(lundi, semaine[-1])) * p["heures_jour"]
            st.caption(f"{total:g} h pointées sur {attendu:g} h attendues.")

    # ------------------------------------------------------------------ journal
    with journal_tab:
        f = st.columns([2, 2, 2])
        with f[0]:
            debut, fin = _periode("Période", "pt_periode_journal")
        sel_collab = f[1].multiselect("Collaborateur", noms, key="pt_journal_collab")
        sel_site = f[2].text_input("Site (code contient)", key="pt_journal_site")
        vue = journal[journal["date"].between(pd.Timestamp(debut), pd.Timestamp(fin)) | journal["date"].isna()]
        if sel_collab:
            vue = vue[vue["collaborateur"].isin(sel_collab)]
        if sel_site:
            vue = vue[vue["site_id"].fillna("").str.contains(sel_site, case=False, regex=False)]
        vue = vue.sort_values(["date", "collaborateur"], ascending=[False, True])
        affichage = vue.assign(activite=vue["activite"].map(lambda a: libelle_act.get(a, a)),
                               date=vue["date"].dt.date).reset_index(drop=True)
        st.caption(f"{len(vue)} pointage(s) · {vue['heures'].sum():g} h. Modifiez directement le tableau "
                   "(ajout en bas, suppression en cochant la ligne) puis enregistrez.")
        if clos_vue := sorted(clos & set(vue["date"].dt.strftime("%Y-%m").dropna())):
            st.warning("Mois clôturé(s) dans la sélection, non modifiables : "
                       + ", ".join(_libelle_mois(m) for m in clos_vue), icon="🔒")
        edite = st.data_editor(
            affichage, key="pt_editeur", num_rows="dynamic", hide_index=True, use_container_width=True, height=480,
            column_order=["date", "collaborateur", "activite", "site_id", "heures", "commentaire"],
            column_config={
                "date": st.column_config.DateColumn("Date", format="DD/MM/YYYY", required=True),
                "collaborateur": st.column_config.SelectboxColumn("Collaborateur", options=noms, required=True),
                "activite": st.column_config.SelectboxColumn("Activité", options=acts["libelle"].tolist(), required=True),
                "site_id": st.column_config.TextColumn("Code site"),
                "heures": st.column_config.NumberColumn("Heures", min_value=0, max_value=24, step=p["pas_heures"], required=True),
                "commentaire": st.column_config.TextColumn("Commentaire", width="large"),
            },
        )
        b = st.columns([1, 1, 3])
        if b[0].button("💾 Enregistrer", type="primary", key="pt_journal_save"):
            edite = edite.assign(activite=edite["activite"].map(lambda a: pointage.trouver_activite(a, cfg) or a))
            edite = edite.dropna(how="all", subset=["date", "collaborateur", "activite", "site_id", "heures"])
            if erreurs := pointage.valider(edite, cfg):
                st.error("Enregistrement refusé :\n\n- " + "\n- ".join(erreurs))
            else:
                try:
                    bilan = base.appliquer(vue, edite)
                except PeriodeCloturee as exc:
                    st.error(str(exc))
                else:
                    _succes(f"Journal enregistré : {bilan['ajoutes']} ajout(s), {bilan['modifies']} modification(s), "
                            f"{bilan['supprimes']} suppression(s).")
        b[1].download_button("⬇️ CSV", vue.to_csv(index=False, sep=";", date_format="%d/%m/%Y").encode("utf-8-sig"),
                             file_name=f"pointages_{debut:%Y%m%d}_{fin:%Y%m%d}.csv", mime="text/csv")

    # ------------------------------------------------------------------ contrôles
    with controles:
        bloc_controles(cfg, journal, sites)

    # ------------------------------------------------------------------ import
    with import_tab:
        st.write("Importez un export de temps (xlsx ou csv) contenant au minimum les colonnes **date**, "
                 "**collaborateur** et **heures**, et idéalement **activité**, **code site** et **commentaire**.")
        fichier = st.file_uploader("Fichier de temps", type=["xlsx", "xls", "csv"], key="pt_import")
        if fichier is not None:
            try:
                lignes, avert = pointage.importer(fichier.getvalue(), fichier.name, cfg)
            except Exception as exc:  # fichier illisible : on l'explique sans planter l'appli
                st.error(f"Lecture impossible : {exc}")
            else:
                for a in avert:
                    st.warning(a)
                dbl = pointage.doublons(journal, lignes)
                en_periode_close = lignes["date"].dt.strftime("%Y-%m").isin(clos)
                erreurs = pointage.valider(lignes, cfg)
                a_importer = ~dbl & ~en_periode_close
                st.caption(f"{len(lignes)} ligne(s) lue(s), {int(dbl.sum())} déjà présente(s) dans le journal, "
                           f"{int(en_periode_close.sum())} sur un mois clôturé (ignorées).")
                st.dataframe(lignes.drop(columns=["id", "saisi_le"]).assign(deja_presente=dbl.values,
                                                                            mois_cloture=en_periode_close.values),
                             hide_index=True, use_container_width=True, height=300)
                if erreurs:
                    st.error(f"{len(erreurs)} erreur(s) à corriger dans le fichier avant import :\n\n- "
                             + "\n- ".join(erreurs[:20]))
                elif st.button(f"Ajouter {int(a_importer.sum())} ligne(s) au journal", type="primary",
                               disabled=not a_importer.any()):
                    n = base.inserer(lignes[a_importer.values])
                    _succes(f"{n} pointage(s) importé(s) depuis {fichier.name}.")

    # ------------------------------------------------------------------ clôture
    with cloture_tab:
        onglet_cloture(cfg, base, journal, sites)


def bloc_controles(cfg: Config, journal: pd.DataFrame, sites: pd.DataFrame) -> None:
    debut, fin = _periode("Période contrôlée", "pt_periode_ctrl")
    saisie_df = pointage.taux_saisie(journal, cfg, debut, fin)
    anomalies = pointage.controles(journal, sites, cfg, debut, fin)
    attendues = float(saisie_df["heures_attendues"].sum()) if not saisie_df.empty else 0.0
    pointees = float(saisie_df["heures_pointees"].sum()) if not saisie_df.empty else 0.0
    c = st.columns(4)
    c[0].metric("Taux de saisie", f"{pointees / attendues * 100:.0f} %" if attendues else "-")
    c[1].metric("Jours non pointés", int(saisie_df["jours_non_pointes"].sum()) if not saisie_df.empty else 0)
    c[2].metric("Anomalies", len(anomalies))
    c[3].metric("dont hautes / critiques", int(anomalies["gravite"].isin(["critique", "haute"]).sum()) if len(anomalies) else 0)
    st.subheader("Taux de saisie par collaborateur")
    st.dataframe(saisie_df, hide_index=True, use_container_width=True, column_config=_colonnes(
        saisie_df,
        taux_saisie_pct=st.column_config.ProgressColumn("Taux de saisie", format="%d %%", min_value=0, max_value=100),
        taux_imputation_pct=st.column_config.NumberColumn("Imputation sites", format="%d %%"),
        dates_non_pointees=st.column_config.TextColumn("Jours non pointés (dates)", width="large"),
    ))
    st.subheader("Anomalies")
    if anomalies.empty:
        st.success("Aucune anomalie de pointage sur la période.")
    else:
        st.dataframe(anomalies, hide_index=True, use_container_width=True, height=380,
                     column_config=_colonnes(anomalies, date=st.column_config.DateColumn("Date", format="DD/MM/YYYY"),
                                             message=st.column_config.TextColumn("Détail", width="large")))


def onglet_cloture(cfg: Config, base: JournalTemps, journal: pd.DataFrame, sites: pd.DataFrame) -> None:
    st.write("Clôturer un mois le verrouille : plus aucun pointage ne peut y être ajouté, modifié ou supprimé "
             "(saisie, journal et import). À faire une fois les contrôles du mois corrigés.")
    clotures = base.clotures().set_index("mois")
    mois_courant = date.today().strftime("%Y-%m")
    tous = sorted(set(journal["date"].dt.strftime("%Y-%m").dropna()) | set(clotures.index) | {mois_courant},
                  reverse=True)
    lignes = []
    for m in tous:
        debut = pd.Period(m).start_time.date()
        fin = pd.Period(m).end_time.date()
        jm = journal[journal["date"].dt.strftime("%Y-%m") == m]
        anomalies = pointage.controles(jm, sites, cfg, debut, fin) if m not in clotures.index else None
        lignes.append({
            "mois": _libelle_mois(m), "pointages": len(jm), "heures": float(jm["heures"].sum()),
            "statut": "🔒 Clôturé" if m in clotures.index else "Ouvert",
            "anomalies": len(anomalies) if anomalies is not None else None,
            "cloture_le": clotures.loc[m, "cloture_le"] if m in clotures.index else "",
            "par": (clotures.loc[m, "par"] or "") if m in clotures.index else "",
        })
    st.dataframe(pd.DataFrame(lignes), hide_index=True, use_container_width=True, column_config={
        "mois": "Mois", "pointages": "Pointages", "heures": "Heures", "statut": "Statut",
        "anomalies": st.column_config.NumberColumn("Anomalies ouvertes", help="Contrôles de l'onglet 🔍 sur le mois."),
        "cloture_le": "Clôturé le", "par": "Par",
    })
    c = st.columns([1.2, 2, 1, 1])
    choix = c[0].selectbox("Mois", tous, format_func=_libelle_mois, key="pt_cloture_mois")
    par = c[1].text_input("Clôturé par", key="pt_cloture_par")
    with c[2]:
        st.write("")
        st.write("")
        if choix not in clotures.index and st.button(
                "🔒 Clôturer", type="primary", key="pt_cloturer", disabled=choix >= mois_courant,
                help="Seul un mois terminé peut être clôturé." if choix >= mois_courant else None):
            base.cloturer(choix, par)
            _succes(f"Mois {_libelle_mois(choix)} clôturé.")
    with c[3]:
        st.write("")
        st.write("")
        if choix in clotures.index and st.button("🔓 Rouvrir", key="pt_rouvrir"):
            base.rouvrir(choix)
            _succes(f"Mois {_libelle_mois(choix)} rouvert.")


# =========================================================================== Pointage via Odoo
def onglet_pointage_odoo(cfg: Config, param: dict, journal: pd.DataFrame, sites: pd.DataFrame,
                         projets: pd.DataFrame | None, erreur: str | None, creer_projets) -> None:
    """Mode Odoo : la saisie se fait dans les feuilles de temps d'Odoo ; ACT contrôle et rapproche."""
    if msg := st.session_state.pop("pt_message", None):
        st.success(msg, icon="✅")
    if erreur:
        st.error(f"Lecture Odoo impossible : {erreur}", icon="🔌")
        return
    st.info(f"Les temps sont saisis dans **Odoo** ({param.get('url')}) et relus ici toutes les "
            f"{param.get('cache_minutes', 5)} min (bouton « Relire Odoo » dans le panneau latéral). "
            "Pour corriger un pointage, modifiez-le dans Odoo.", icon="🔗")
    controles, temps, rappro = st.tabs(["🔍 Contrôles", "📒 Temps Odoo", "🔗 Rapprochement sites / projets"])
    with controles:
        bloc_controles(cfg, journal, sites)
    with temps:
        debut, fin = _periode("Période", "odoo_periode")
        acts = pointage.activites(cfg)
        libelle_act = dict(zip(acts["code"], acts["libelle"]))
        vue = journal[journal["date"].between(pd.Timestamp(debut), pd.Timestamp(fin))].sort_values("date", ascending=False)
        vue = vue.assign(activite=vue["activite"].map(lambda a: libelle_act.get(a, a)))
        st.caption(f"{len(vue)} ligne(s) · {vue['heures'].sum():g} h. L'activité ACT est déduite de la tâche ou de la "
                   "description Odoo (mots-clés de config/odoo.yaml) ; le code site, du nom du projet.")
        colonnes = ["date", "collaborateur", "projet_odoo", "tache_odoo", "site_id", "activite", "heures", "cout_odoo",
                    "commentaire"]
        st.dataframe(vue[[c for c in colonnes if c in vue.columns]], hide_index=True, use_container_width=True,
                     height=480, column_config={
                         "date": st.column_config.DateColumn("Date", format="DD/MM/YYYY"),
                         "collaborateur": "Collaborateur", "projet_odoo": "Projet Odoo", "tache_odoo": "Tâche Odoo",
                         "site_id": "Code site", "activite": "Activité ACT", "heures": "Heures",
                         "cout_odoo": st.column_config.NumberColumn("Coût Odoo", format="%.2f €"),
                         "commentaire": st.column_config.TextColumn("Description", width="large")})
    with rappro:
        if projets is None:
            st.warning("Liste des projets Odoo indisponible.")
            return
        r = odoo.rapprocher(sites, projets)
        c = st.columns(3)
        c[0].metric("Projets Odoo reliés à un site", int(projets["site_id"].astype(str).isin(set(sites["site_id"].astype(str))).sum()))
        c[1].metric("Sites en cours sans projet Odoo", len(r["sites_sans_projet"]))
        c[2].metric("Projets Odoo sans site reconnu", len(r["projets_sans_site"]))
        st.subheader("Projets Odoo dont le code ne correspond à aucun site Fmapp")
        st.caption("Leurs temps ne sont imputés à aucun site : renommer le projet dans Odoo (code site en tête) "
                   "ou l'ajouter aux projets internes de config/odoo.yaml.")
        st.dataframe(r["projets_sans_site"].rename(columns={"id": "ID Odoo", "name": "Projet", "site_id": "Code lu"}),
                     hide_index=True, use_container_width=True, height=220)
        st.subheader("Sites en cours sans projet Odoo")
        st.dataframe(r["sites_sans_projet"], hide_index=True, use_container_width=True, height=300,
                     column_config=_colonnes(r["sites_sans_projet"]))
        creation = param.get("creation_projets") or {}
        if r["sites_sans_projet"].empty:
            return
        if not creation.get("actif"):
            st.caption("La création automatique de projets dans Odoo est désactivée (creation_projets.actif "
                       "dans config/odoo.yaml).")
            return
        modele = creation.get("modele_nom", "{site_id} - {site_nom}")
        choix = st.multiselect("Sites pour lesquels créer un projet Odoo", r["sites_sans_projet"]["site_id"].tolist(),
                               key="odoo_creation_sites")
        if choix:
            apercu = r["sites_sans_projet"][r["sites_sans_projet"]["site_id"].isin(choix)]
            st.caption("Noms des projets créés : " + ", ".join(
                modele.format(**{k: ("" if pd.isna(v) else v) for k, v in l.items()}) for _, l in apercu.head(5).iterrows())
                + (" …" if len(apercu) > 5 else ""))
            confirme = st.checkbox(f"Je confirme la création de {len(choix)} projet(s) dans Odoo", key="odoo_confirme")
            if st.button("Créer dans Odoo", type="primary", disabled=not confirme, key="odoo_creer"):
                try:
                    ids = creer_projets(apercu)
                except odoo.ErreurOdoo as exc:
                    st.error(str(exc))
                else:
                    _succes(f"{len(ids)} projet(s) créé(s) dans Odoo.")


# =========================================================================== Contrôle de gestion
def bloc_budgets(cfg: Config, synth: pd.DataFrame) -> None:
    chemin = gestion.chemin_budgets(cfg)
    nb_fichier = int((synth["source_budget"] == "fichier").sum())
    with st.expander(f"📋 Budgets site par site · {nb_fichier} site(s) avec un budget propre, "
                     f"{len(synth) - nb_fichier} au budget de leur projet"):
        st.write("Par défaut, chaque site prend le budget de son projet (`config/gestion.yaml`). Pour donner un budget "
                 "propre à certains sites, téléchargez le modèle, ajustez les colonnes **heures** et **prix_vente**, "
                 "puis réimportez-le (seuls les sites présents dans le fichier sont modifiés).")
        actuels = gestion.budgets_sites(synth, cfg)
        modele = synth[["site_id", "site_nom", "projet"]].merge(actuels, on="site_id").rename(
            columns={"budget_heures": "heures"})
        c = st.columns([1, 1, 2])
        c[0].download_button("⬇️ Modèle (budgets actuels)",
                             modele.to_csv(sep=";", index=False, decimal=",").encode("utf-8-sig"),
                             file_name="budgets_sites.csv", mime="text/csv")
        if chemin.exists() and c[1].button("Revenir aux budgets par projet", key="cg_budgets_raz"):
            chemin.unlink()
            _succes("Budgets site par site supprimés : chaque site reprend le budget de son projet.", "cg_message")
        fichier = st.file_uploader("Fichier de budgets (xlsx ou csv)", type=["xlsx", "xls", "csv"], key="cg_budgets")
        if fichier is not None:
            try:
                budgets = gestion.lire_budgets(fichier.getvalue(), fichier.name)
            except Exception as exc:  # fichier illisible : on l'explique sans planter l'appli
                st.error(f"Lecture impossible : {exc}")
                return
            connus = budgets["site_id"].isin(set(synth["site_id"]))
            incomplets = budgets["budget_heures"].isna() & budgets["prix_vente"].isna()
            st.caption(f"{len(budgets)} site(s) lu(s) : {int(connus.sum())} dans le périmètre affiché, "
                       f"{int((~connus).sum())} hors périmètre ou inconnu(s), {int(incomplets.sum())} sans valeur (ignoré(s)).")
            st.dataframe(budgets.assign(dans_le_perimetre=connus.values), hide_index=True, use_container_width=True,
                         height=220)
            if st.button(f"Enregistrer {int((~incomplets).sum())} budget(s)", type="primary", key="cg_budgets_ok",
                         disabled=bool(incomplets.all())):
                n = gestion.enregistrer_budgets(budgets[~incomplets.values], cfg)
                _succes(f"{n} budget(s) site enregistré(s).", "cg_message")


def onglet_gestion(cfg: Config, journal_val: pd.DataFrame, synth: pd.DataFrame) -> None:
    if msg := st.session_state.pop("cg_message", None):
        st.success(msg, icon="✅")
    bloc_budgets(cfg, synth)
    if journal_val.empty:
        st.info("Aucun pointage : le contrôle de gestion s'affichera dès que des temps seront saisis "
                "ou importés dans l'onglet ⏱️ Pointage.")
        return
    kpi = gestion.indicateurs(synth, journal_val)
    c = st.columns(6)
    c[0].metric("Heures sur sites", _heures(kpi["heures_sites"]), help="Heures pointées sur les sites du périmètre filtré.")
    c[1].metric("Coût réalisé", _euros(kpi["cout_sites"]))
    c[2].metric("Valeur acquise", _heures(kpi["heures_acquises"]),
                help="Heures « gagnées » par l'avancement : budget des étapes terminées + moitié de l'étape en cours.")
    c[3].metric("Écart réalisé / acquis", f"{kpi['ecart_heures']:+,.0f} h".replace(",", " "),
                f"{kpi['ecart_pct']:+.0f} %", delta_color="inverse")
    c[4].metric("Atterrissage", _heures(kpi["atterrissage_heures"]),
                f"{kpi['atterrissage_heures'] - kpi['budget_heures']:+,.0f} h vs budget".replace(",", " "), delta_color="inverse",
                help="Réalisé + budget restant à acquérir (le reste est supposé se dérouler au budget).")
    c[5].metric("Marge prévue", f"{kpi['marge_pct']:.1f} %", _euros(kpi["marge_prevue"]), delta_color="off")

    g, d = st.columns(2)
    with g:
        st.subheader("Temps pointés par mois")
        m = gestion.mensuel(journal_val)
        fig = go.Figure()
        fig.add_bar(x=m["mois"], y=m["heures_sites"], name="Sur sites", marker_color="#2E86C1")
        fig.add_bar(x=m["mois"], y=m["heures_internes"], name="Interne", marker_color="#AEB6BF")
        fig.add_scatter(x=m["mois"], y=m["cout"], name="Coût (€)", yaxis="y2", mode="lines+markers", line_color="#1F3A5F")
        fig.update_layout(barmode="stack", height=340, margin=MARGES, legend={"orientation": "h", "y": -0.2},
                          yaxis={"title": "heures"}, yaxis2={"title": "€", "overlaying": "y", "side": "right", "showgrid": False})
        st.plotly_chart(fig, use_container_width=True)
        st.caption("Tous les pointages, y compris hors périmètre filtré.")
    with d:
        st.subheader("Réalisé vs valeur acquise par projet")
        pp = gestion.synthese_par(synth, "projet")
        fig = go.Figure()
        fig.add_bar(x=pp["projet"], y=pp["heures_acquises"], name="Valeur acquise", marker_color="#AEB6BF")
        fig.add_bar(x=pp["projet"], y=pp["heures_realisees"], name="Réalisé", marker_color="#1F3A5F")
        fig.update_layout(barmode="group", height=340, margin=MARGES, legend={"orientation": "h", "y": -0.2},
                          yaxis={"title": "heures"})
        st.plotly_chart(fig, use_container_width=True)
        st.caption("Réalisé au-dessus de la valeur acquise = on consomme plus d'heures que l'avancement ne le justifie.")

    st.subheader("Sites par statut de gestion")
    compte = synth["statut_gestion"].value_counts().reindex(gestion.STATUTS, fill_value=0)
    c = st.columns(len(compte))
    for i, (statut, n) in enumerate(compte.items()):
        c[i].metric(statut, int(n))
    defaut = [s for s in ["Budget dépassé", "Dérive critique", "Dérive"] if compte.get(s, 0)]
    choix = st.multiselect("Afficher les statuts", gestion.STATUTS, default=defaut or gestion.STATUTS, key="cg_statuts")
    vue = (synth[synth["statut_gestion"].isin(choix)] if choix else synth).drop(columns=["termine", "abandonne", "source_budget"])
    st.dataframe(
        vue, hide_index=True, use_container_width=True, height=420,
        column_config=_colonnes(
            vue,
            consommation_pct=st.column_config.ProgressColumn("Budget consommé", format="%d %%", min_value=0, max_value=100),
            avancement_pct=st.column_config.NumberColumn("Avancement", format="%d %%"),
            part_acquise_pct=st.column_config.NumberColumn("Part acquise", format="%.0f %%"),
            dernier_pointage=st.column_config.DateColumn("Dernier pointage", format="DD/MM/YYYY"),
        ),
    )

    st.subheader("Synthèse")
    axe = st.radio("Regrouper par", ["projet", "region", "responsable"], horizontal=True, key="cg_axe",
                   format_func={"projet": "Projet", "region": "Région", "responsable": "Responsable"}.get)
    par_axe = gestion.synthese_par(synth, axe)
    st.dataframe(par_axe, hide_index=True, use_container_width=True, column_config=_colonnes(par_axe))

    g, d = st.columns([3, 2])
    with g:
        st.subheader("Temps par collaborateur")
        pc = gestion.par_collaborateur(journal_val)
        st.dataframe(pc, hide_index=True, use_container_width=True, column_config=_colonnes(
            pc, taux_imputation_pct=st.column_config.ProgressColumn("Imputation sites", format="%d %%",
                                                                    min_value=0, max_value=100)))
    with d:
        st.subheader("Temps par activité")
        pa = gestion.par_activite(journal_val)
        st.dataframe(pa, hide_index=True, use_container_width=True, column_config=_colonnes(pa))

    st.download_button("⬇️ Télécharger le contrôle de gestion (Excel)", gestion.export_excel(synth, journal_val),
                       file_name=f"ACT_controle_gestion_{datetime.now():%Y%m%d_%H%M}.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", type="primary")
    st.caption("Méthode : coût = heures × taux horaire du profil ; budget par projet (config/gestion.yaml) ; "
               "valeur acquise = budget × part des étapes terminées + moitié de l'étape en cours ; "
               "atterrissage = réalisé + budget restant à acquérir ; un site abandonné n'est pas facturé.")
