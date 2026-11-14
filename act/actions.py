"""Construction du plan d'actions priorisé."""
from __future__ import annotations

import pandas as pd

from .config import Config


def niveau(score: float, poids: dict) -> str:
    if score >= poids.get("critique", 100):
        return "P1 - Critique"
    if score >= poids.get("haute", 50):
        return "P2 - Haute"
    if score >= poids.get("moyenne", 20):
        return "P3 - Moyenne"
    return "P4 - Normale"


def construire_plan(sites: pd.DataFrame, alertes: pd.DataFrame, config: Config,
                    reference: pd.Timestamp | None = None) -> pd.DataFrame:
    """Une ligne par site en cours : prochaine action, porteur, échéance et priorité."""
    reference = pd.Timestamp(reference or pd.Timestamp.now()).normalize()
    poids = config.regles.get("poids_priorite") or {}
    wf = config.workflow
    actifs = sites[~sites["termine"] & ~sites["abandonne"]].copy()

    if alertes is not None and not alertes.empty:
        score_alerte = alertes.assign(
            pts=alertes["gravite"].astype(str).map(lambda g: poids.get(g, 0))
        ).groupby("site_id").agg(score=("pts", "sum"), motifs=("message", lambda m: " | ".join(m)))
    else:
        score_alerte = pd.DataFrame(columns=["score", "motifs"])

    lignes = []
    for _, s in actifs.iterrows():
        etape = wf.par_code(s["etape_code"]) if pd.notna(s["etape_code"]) else None
        action = etape.action_suivante if etape and etape.action_suivante else "Qualifier l'étape du site dans Fmapp"
        porteur = s["responsable"] if pd.notna(s["responsable"]) else (etape.porteur if etape else None)
        if etape and etape.porteur and pd.notna(s["responsable"]):
            porteur = f"{s['responsable']} ({etape.porteur})"
        echeance = s["date_echeance_etape"]
        if pd.notna(s["date_objectif"]) and (pd.isna(echeance) or s["date_objectif"] < echeance):
            echeance = s["date_objectif"]
        sid = s["site_id"]
        score = float(score_alerte["score"].get(sid, 0)) if sid in score_alerte.index else 0.0
        motifs = score_alerte["motifs"].get(sid, "") if sid in score_alerte.index else ""
        # Bonus : échéance proche (7 jours) même sans alerte.
        if pd.notna(echeance) and 0 <= (echeance - reference).days <= 7 and score < poids.get("moyenne", 20):
            score += poids.get("moyenne", 20)
            motifs = (motifs + " | " if motifs else "") + "Échéance dans moins de 7 j"
        lignes.append({
            "priorite": niveau(score, poids),
            "score": score,
            "site_id": sid,
            "site_nom": s["site_nom"],
            "region": s["region"],
            "projet": s["projet"],
            "etape": s["etape_libelle"] if pd.notna(s["etape_libelle"]) else s["etape"],
            "action": action,
            "porteur": porteur,
            "echeance": echeance,
            "jours_restants": (echeance - reference).days if pd.notna(echeance) else pd.NA,
            "motifs": motifs,
            "statut": s["statut"],
            "commentaire": s["commentaire"],
        })
    plan = pd.DataFrame(lignes)
    if plan.empty:
        return plan
    return plan.sort_values(["score", "jours_restants"], ascending=[False, True], na_position="last").reset_index(drop=True)
