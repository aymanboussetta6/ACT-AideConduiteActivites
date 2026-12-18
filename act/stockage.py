"""Stockage du journal des temps dans une base SQLite (un seul fichier, sans serveur).

Chaque opération n'écrit que les lignes concernées, dans une transaction : plusieurs personnes
peuvent saisir en même temps sans écraser le travail des autres. Les mois clôturés sont verrouillés.
"""
from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

import pandas as pd

from .pointage import COLONNES, lire_journal, typer

SCHEMA = """
CREATE TABLE IF NOT EXISTS pointages (
    id TEXT PRIMARY KEY,
    date TEXT NOT NULL,
    collaborateur TEXT NOT NULL,
    activite TEXT NOT NULL,
    site_id TEXT,
    heures REAL NOT NULL,
    commentaire TEXT,
    saisi_le TEXT
);
CREATE INDEX IF NOT EXISTS idx_pointages_date ON pointages(date);
CREATE TABLE IF NOT EXISTS clotures (
    mois TEXT PRIMARY KEY,
    cloture_le TEXT NOT NULL,
    par TEXT
);
"""
CHAMPS_MODIFIABLES = ["date", "collaborateur", "activite", "site_id", "heures", "commentaire"]


class PeriodeCloturee(ValueError):
    """Tentative de modification d'un mois clôturé."""


def _valeurs(ligne: pd.Series) -> tuple:
    def v(x):
        return None if pd.isna(x) else x
    return (ligne["id"], ligne["date"].strftime("%Y-%m-%d"), ligne["collaborateur"], ligne["activite"],
            v(ligne["site_id"]), float(ligne["heures"]), v(ligne["commentaire"]),
            ligne["saisi_le"].strftime("%Y-%m-%d %H:%M:%S") if pd.notna(ligne["saisi_le"]) else None)


def _mois(dates: pd.Series) -> set[str]:
    return set(pd.to_datetime(dates, errors="coerce").dropna().dt.strftime("%Y-%m"))


class JournalTemps:
    def __init__(self, chemin: Path):
        self.chemin = Path(chemin)
        neuve = not self.chemin.exists()
        self.chemin.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connexion()) as c:
            c.execute("PRAGMA journal_mode=WAL")
            c.executescript(SCHEMA)
        # Reprise automatique d'un ancien journal CSV posé dans le même dossier.
        ancien = self.chemin.with_name("pointages.csv")
        if neuve and ancien.exists():
            self.inserer(lire_journal(ancien))

    def _connexion(self) -> sqlite3.Connection:
        return sqlite3.connect(self.chemin, timeout=15)

    # ------------------------------------------------------------------ lecture
    def lire(self) -> pd.DataFrame:
        with closing(self._connexion()) as c:
            df = pd.read_sql_query(f"SELECT {', '.join(COLONNES)} FROM pointages", c, dtype={"site_id": "string"})
        df["date"] = pd.to_datetime(df["date"], format="%Y-%m-%d", errors="coerce")
        return typer(df)

    def est_vide(self) -> bool:
        with closing(self._connexion()) as c:
            return c.execute("SELECT COUNT(*) FROM pointages").fetchone()[0] == 0

    # ------------------------------------------------------------------ clôtures
    def clotures(self) -> pd.DataFrame:
        with closing(self._connexion()) as c:
            return pd.read_sql_query("SELECT mois, cloture_le, par FROM clotures ORDER BY mois", c)

    def mois_clotures(self) -> set[str]:
        return set(self.clotures()["mois"])

    def cloturer(self, mois: str, par: str | None = None) -> None:
        with closing(self._connexion()) as c, c:
            c.execute("INSERT OR REPLACE INTO clotures VALUES (?, ?, ?)",
                      (mois, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), par or None))

    def rouvrir(self, mois: str) -> None:
        with closing(self._connexion()) as c, c:
            c.execute("DELETE FROM clotures WHERE mois = ?", (mois,))

    def _verifier(self, c: sqlite3.Connection, mois: set[str]) -> None:
        clos = {r[0] for r in c.execute("SELECT mois FROM clotures")} & mois
        if clos:
            noms = ", ".join(pd.Period(m).strftime("%m/%Y") for m in sorted(clos))
            raise PeriodeCloturee(f"Période clôturée : {noms}. Rouvrez le mois pour le modifier.")

    # ------------------------------------------------------------------ écriture
    def inserer(self, lignes: pd.DataFrame | list[dict]) -> int:
        df = typer(pd.DataFrame(lignes))
        if df.empty:
            return 0
        df["saisi_le"] = df["saisi_le"].fillna(pd.Timestamp.now().floor("s"))
        with closing(self._connexion()) as c, c:
            self._verifier(c, _mois(df["date"]))
            c.executemany(f"INSERT INTO pointages ({', '.join(COLONNES)}) VALUES ({', '.join('?' * len(COLONNES))})",
                          [_valeurs(l) for _, l in df.iterrows()])
        return len(df)

    def appliquer(self, original: pd.DataFrame, edite: pd.DataFrame) -> dict[str, int]:
        """Enregistre les modifications d'une vue : `original` est la vue affichée, `edite` la vue modifiée.

        Seules les lignes réellement ajoutées, modifiées ou supprimées sont écrites, ce qui préserve
        les saisies faites entre-temps par d'autres personnes sur d'autres lignes.
        """
        original = typer(original).set_index("id")
        edite = typer(edite)
        ids_edites = set(edite["id"])
        supprimes = [i for i in original.index if i not in ids_edites]
        nouveaux = edite[~edite["id"].isin(original.index)].copy()
        communs = edite[edite["id"].isin(original.index)].set_index("id")

        def egal(x, y) -> bool:
            if pd.isna(x) or pd.isna(y):
                return bool(pd.isna(x) and pd.isna(y))
            return bool(x == y)

        def change(i) -> bool:
            a, b = original.loc[i, CHAMPS_MODIFIABLES], communs.loc[i, CHAMPS_MODIFIABLES]
            return not all(egal(x, y) for x, y in zip(a, b))

        modifies = communs.loc[[i for i in communs.index if change(i)]].reset_index()
        mois = (_mois(original.loc[supprimes, "date"]) | _mois(nouveaux["date"]) | _mois(modifies["date"])
                | _mois(original.loc[modifies["id"], "date"]))
        maintenant = pd.Timestamp.now().floor("s")
        nouveaux["saisi_le"] = maintenant
        modifies["saisi_le"] = maintenant
        with closing(self._connexion()) as c, c:
            self._verifier(c, mois)
            c.executemany("DELETE FROM pointages WHERE id = ?", [(i,) for i in supprimes])
            c.executemany("UPDATE pointages SET date=?, collaborateur=?, activite=?, site_id=?, heures=?, commentaire=?, "
                          "saisi_le=? WHERE id=?", [(*_valeurs(l)[1:], l["id"]) for _, l in modifies.iterrows()])
            c.executemany(f"INSERT INTO pointages ({', '.join(COLONNES)}) VALUES ({', '.join('?' * len(COLONNES))})",
                          [_valeurs(l) for _, l in nouveaux.iterrows()])
        return {"ajoutes": len(nouveaux), "modifies": len(modifies), "supprimes": len(supprimes)}
