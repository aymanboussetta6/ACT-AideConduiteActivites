"""Chargement de la configuration (mapping, workflow, règles)."""
from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

RACINE = Path(__file__).resolve().parent.parent
DOSSIER_CONFIG = RACINE / "config"


def normaliser_texte(valeur: Any) -> str:
    """Minuscules, sans accents ni espaces superflus : sert aux comparaisons."""
    if valeur is None:
        return ""
    texte = str(valeur).strip().lower()
    texte = unicodedata.normalize("NFKD", texte)
    texte = "".join(c for c in texte if not unicodedata.combining(c))
    return " ".join(texte.replace("_", " ").replace("-", " ").split())


@dataclass
class Etape:
    code: str
    libelle: str
    ordre: int
    alias: list[str] = field(default_factory=list)
    sla_jours: float | None = None
    porteur: str | None = None
    action_suivante: str | None = None
    colonne_date: str | None = None
    finale: bool = False

    def correspond(self, valeur: Any) -> bool:
        cible = normaliser_texte(valeur)
        if not cible:
            return False
        candidats = [self.code, self.libelle, *self.alias]
        return any(normaliser_texte(c) == cible for c in candidats)


@dataclass
class Workflow:
    etapes: list[Etape]

    def trouver(self, valeur: Any) -> Etape | None:
        for etape in self.etapes:
            if etape.correspond(valeur):
                return etape
        return None

    def par_code(self, code: str) -> Etape | None:
        return next((e for e in self.etapes if e.code == code), None)

    @property
    def nb_etapes(self) -> int:
        return len(self.etapes)

    @property
    def ordre_final(self) -> int:
        finales = [e.ordre for e in self.etapes if e.finale]
        return finales[0] if finales else self.etapes[-1].ordre


@dataclass
class Config:
    mapping: dict[str, Any]
    workflow: Workflow
    regles: dict[str, Any]
    gestion: dict[str, Any] = field(default_factory=dict)
    racine: Path = RACINE

    @property
    def source(self) -> dict[str, Any]:
        return self.mapping.get("source", {}) or {}

    @property
    def mode(self) -> str:
        return self.mapping.get("mode", "etape_courante")

    @property
    def colonnes(self) -> dict[str, Any]:
        return self.mapping.get("colonnes", {}) or {}

    @property
    def statuts_bloquants(self) -> set[str]:
        return {normaliser_texte(s) for s in self.mapping.get("statuts_bloquants", []) or []}

    @property
    def statuts_abandon(self) -> set[str]:
        return {normaliser_texte(s) for s in self.mapping.get("statuts_abandon", []) or []}

    def chemin(self, valeur: str | Path) -> Path:
        p = Path(valeur)
        return p if p.is_absolute() else self.racine / p

    @property
    def dossier_historique(self) -> Path:
        dossier = (self.regles.get("historique") or {}).get("dossier", "data/historique")
        return self.chemin(dossier)


def _lire_yaml(chemin: Path) -> dict[str, Any]:
    with open(chemin, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def construire_workflow(donnees: dict[str, Any]) -> Workflow:
    etapes = []
    for i, e in enumerate(donnees.get("etapes", []), start=1):
        etapes.append(
            Etape(
                code=str(e["code"]),
                libelle=str(e.get("libelle", e["code"])),
                ordre=i,
                alias=[str(a) for a in (e.get("alias") or [])],
                sla_jours=e.get("sla_jours"),
                porteur=e.get("porteur"),
                action_suivante=e.get("action_suivante"),
                colonne_date=e.get("colonne_date"),
                finale=bool(e.get("finale", False)),
            )
        )
    if not etapes:
        raise ValueError("Le workflow ne contient aucune étape (config/workflow.yaml).")
    return Workflow(etapes)


def charger_config(dossier: Path | str = DOSSIER_CONFIG) -> Config:
    dossier = Path(dossier)
    return Config(
        mapping=_lire_yaml(dossier / "mapping.yaml"),
        workflow=construire_workflow(_lire_yaml(dossier / "workflow.yaml")),
        regles=_lire_yaml(dossier / "regles.yaml"),
        gestion=_lire_yaml(dossier / "gestion.yaml") if (dossier / "gestion.yaml").exists() else {},
    )
