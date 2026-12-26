"""Journal des essais et coffre (ADR 0004), dans une base SQLite locale."""

from __future__ import annotations

import json
import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from .errors import RefusedError, UsageError

SCHEMA = """
BEGIN;
CREATE TABLE IF NOT EXISTS runs (
    run_id TEXT PRIMARY KEY,
    created_at INTEGER NOT NULL,
    config_key TEXT NOT NULL,
    result TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS vault (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    start_ms INTEGER NOT NULL,
    opened_at INTEGER,
    result TEXT
);
COMMIT;
"""


class Journal:
    def __init__(self, path: Path) -> None:
        self.path = path

    @contextmanager
    def _open(self) -> Iterator[sqlite3.Connection]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path, timeout=10)
        try:
            connection.executescript(SCHEMA)
            with connection:
                yield connection
        finally:
            connection.close()

    def record(self, config_key: str, result: dict) -> None:
        """Enregistre un run ; relancer le même calcul n'ajoute rien."""
        with self._open() as db:
            db.execute(
                "INSERT OR IGNORE INTO runs VALUES (?, ?, ?, ?)",
                (result["run_id"], _now(), config_key, json.dumps(result)),
            )

    def trial_count(self) -> int:
        """Nombre de configurations différentes déjà essayées dans ce labo."""
        with self._open() as db:
            return db.execute("SELECT COUNT(DISTINCT config_key) FROM runs").fetchone()[0]

    def runs(self) -> list[dict]:
        with self._open() as db:
            rows = db.execute("SELECT result FROM runs ORDER BY created_at DESC, rowid DESC")
            return [json.loads(row[0]) for row in rows]

    def run(self, run_id: str) -> dict:
        with self._open() as db:
            row = db.execute("SELECT result FROM runs WHERE run_id = ?", (run_id,)).fetchone()
        if row is None:
            raise UsageError(f"Run inconnu : {run_id}")
        return json.loads(row[0])

    def fix_vault(self, start_ms: int) -> int:
        """Fixe le début du coffre une fois pour toutes ; renvoie la date en vigueur."""
        with self._open() as db:
            db.execute("INSERT OR IGNORE INTO vault (id, start_ms) VALUES (1, ?)", (start_ms,))
            return db.execute("SELECT start_ms FROM vault").fetchone()[0]

    def vault(self) -> dict | None:
        with self._open() as db:
            row = db.execute("SELECT start_ms, opened_at, result FROM vault").fetchone()
        if row is None:
            return None
        return {
            "start": row[0],
            "opened_at": row[1],
            "result": json.loads(row[2]) if row[2] else None,
        }

    def open_vault(self, result: dict) -> None:
        with self._open() as db:
            changed = db.execute(
                "UPDATE vault SET opened_at = ?, result = ? WHERE id = 1 AND opened_at IS NULL",
                (_now(), json.dumps(result)),
            ).rowcount
        if not changed:
            raise RefusedError("Le coffre a déjà été ouvert.")


def _now() -> int:
    return int(time.time() * 1000)
