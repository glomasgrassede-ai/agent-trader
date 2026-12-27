"""Journal des essais et coffre (ADR 0004), dans une base SQLite locale."""

from __future__ import annotations

import json
import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from .errors import RefusedError, UsageError

MAX_CALLS = 5000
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
CREATE TABLE IF NOT EXISTS blind_markets (
    id INTEGER PRIMARY KEY,
    created_at INTEGER NOT NULL,
    symbol TEXT NOT NULL,
    interval TEXT NOT NULL,
    start_ms INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS hypotheses (
    id INTEGER PRIMARY KEY,
    created_at INTEGER NOT NULL,
    content TEXT NOT NULL,
    concluded_at INTEGER,
    conclusion TEXT
);
CREATE TABLE IF NOT EXISTS hypothesis_runs (
    hypothesis_id INTEGER NOT NULL REFERENCES hypotheses (id),
    run_id TEXT NOT NULL REFERENCES runs (run_id),
    verdict TEXT,
    PRIMARY KEY (hypothesis_id, run_id)
);
CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY,
    created_at INTEGER NOT NULL,
    content TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS paper_accounts (
    id INTEGER PRIMARY KEY,
    created_at INTEGER NOT NULL,
    content TEXT NOT NULL,
    stopped_at INTEGER
);
DROP INDEX IF EXISTS one_active_account;
CREATE UNIQUE INDEX IF NOT EXISTS one_active_account_per_owner
    ON paper_accounts (coalesce(json_extract(content, '$.owner'), 'agent'))
    WHERE stopped_at IS NULL;
CREATE TABLE IF NOT EXISTS paper_decisions (
    account_id INTEGER NOT NULL REFERENCES paper_accounts (id),
    execute_at INTEGER NOT NULL,
    recorded_at INTEGER NOT NULL,
    content TEXT NOT NULL,
    PRIMARY KEY (account_id, execute_at)
);
CREATE TABLE IF NOT EXISTS sprints (
    id INTEGER PRIMARY KEY,
    created_at INTEGER NOT NULL,
    content TEXT NOT NULL,
    stop_requested INTEGER NOT NULL DEFAULT 0,
    ended_at INTEGER,
    result TEXT
);
CREATE TABLE IF NOT EXISTS sprint_events (
    id INTEGER PRIMARY KEY,
    sprint_id INTEGER NOT NULL REFERENCES sprints (id),
    kind TEXT NOT NULL,
    content TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS sprint_events_of ON sprint_events (sprint_id, id);
CREATE TABLE IF NOT EXISTS lessons (
    id INTEGER PRIMARY KEY,
    created_at INTEGER NOT NULL,
    content TEXT NOT NULL,
    refused_at INTEGER
);
CREATE TABLE IF NOT EXISTS agent_calls (
    id INTEGER PRIMARY KEY,
    created_at INTEGER NOT NULL,
    session TEXT NOT NULL,
    tool TEXT NOT NULL,
    arguments TEXT NOT NULL,
    duration_ms INTEGER NOT NULL,
    error TEXT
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

    def record(self, config_key: str, result: dict, hypothesis_id: int | None = None) -> None:
        """Enregistre un run ; relancer le même calcul n'ajoute rien."""
        comparison = result["comparison"]
        with self._open() as db:
            if hypothesis_id is not None:
                _require_open(db, hypothesis_id)
                db.execute(
                    "INSERT OR IGNORE INTO hypothesis_runs VALUES (?, ?, ?)",
                    (hypothesis_id, result["run_id"], comparison and comparison["verdict"]),
                )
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

    def add_hypothesis(self, content: dict) -> dict:
        with self._open() as db:
            row = db.execute(
                "INSERT INTO hypotheses (created_at, content) VALUES (?, ?)",
                (_now(), json.dumps(content)),
            )
            return _hypothesis(db, row.lastrowid)

    def hypothesis(self, hypothesis_id: int) -> dict:
        with self._open() as db:
            return _hypothesis(db, hypothesis_id)

    def hypotheses(self) -> list[dict]:
        with self._open() as db:
            ids = db.execute("SELECT id FROM hypotheses ORDER BY id DESC").fetchall()
            return [_hypothesis(db, row[0]) for row in ids]

    def require_open_hypothesis(self, hypothesis_id: int) -> None:
        with self._open() as db:
            _require_open(db, hypothesis_id)

    def conclude(self, hypothesis_id: int, outcome: str, explanation: str) -> dict:
        """Clôt une hypothèse, une seule fois, en s'appuyant sur ses runs."""
        with self._open() as db:
            db.execute("BEGIN IMMEDIATE")
            hypothesis = _require_open(db, hypothesis_id)
            if not hypothesis["runs"]:
                raise RefusedError("Aucun test pour cette hypothèse : rien à conclure.")
            fresh = [run["verdict"] for run in hypothesis["runs"] if not run["known_before"]]
            if outcome == "supported" and hypothesis["expected"] not in fresh:
                raise RefusedError(
                    f"Aucun nouveau run ne donne le résultat attendu ({hypothesis['expected']}). "
                    "Un run déjà au journal avant l'hypothèse ne la confirme pas. "
                    "Concluez par refuted ou inconclusive."
                )
            conclusion = json.dumps({"outcome": outcome, "explanation": explanation})
            db.execute(
                "UPDATE hypotheses SET concluded_at = ?, conclusion = ? WHERE id = ?",
                (_now(), conclusion, hypothesis_id),
            )
            return _hypothesis(db, hypothesis_id)

    def add_report(self, content: dict) -> dict:
        with self._open() as db:
            row = db.execute(
                "INSERT INTO reports (created_at, content) VALUES (?, ?)",
                (_now(), json.dumps(content)),
            )
            number = row.lastrowid
        return self.report(number)

    def report(self, number: int) -> dict:
        with self._open() as db:
            row = db.execute(
                "SELECT id, created_at, content FROM reports WHERE id = ?", (number,)
            ).fetchone()
        if row is None:
            raise UsageError(f"Rapport inconnu : {number}")
        return {"report_id": row[0], "created_at": row[1], **json.loads(row[2])}

    def reports(self) -> list[dict]:
        with self._open() as db:
            rows = db.execute("SELECT id, created_at, content FROM reports ORDER BY id DESC")
            return [
                {"report_id": row[0], "created_at": row[1], **json.loads(row[2])} for row in rows
            ]

    def add_paper_account(self, content: dict, now_ms: int) -> dict:
        with self._open() as db:
            try:
                db.execute(
                    "INSERT INTO paper_accounts (created_at, content) VALUES (?, ?)",
                    (now_ms, json.dumps(content)),
                )
            except sqlite3.IntegrityError:
                raise RefusedError(
                    "Un compte fictif est déjà actif. Arrêtez-le d'abord : trader paper stop"
                ) from None
        return self.paper_accounts(content["owner"])[0]

    def paper_accounts(self, owner: str) -> list[dict]:
        """Comptes de `owner`, le plus récent d'abord ; un seul peut être actif."""
        with self._open() as db:
            rows = db.execute(
                "SELECT id, created_at, stopped_at, content FROM paper_accounts "
                "WHERE coalesce(json_extract(content, '$.owner'), 'agent') = ? ORDER BY id DESC",
                (owner,),
            )
            return [
                {
                    "account_id": row[0],
                    "created_at": row[1],
                    "stopped_at": row[2],
                    **json.loads(row[3]),
                }
                for row in rows
            ]

    def stop_paper_account(self, account_id: int, now_ms: int) -> None:
        with self._open() as db:
            db.execute(
                "UPDATE paper_accounts SET stopped_at = ? WHERE id = ? AND stopped_at IS NULL",
                (now_ms, account_id),
            )

    def add_paper_decision(
        self, account_id: int, execute_at: int, recorded_at: int, content: dict
    ) -> None:
        with self._open() as db:
            try:
                db.execute(
                    "INSERT INTO paper_decisions VALUES (?, ?, ?, ?)",
                    (account_id, execute_at, recorded_at, json.dumps(content)),
                )
            except sqlite3.IntegrityError:
                raise RefusedError(
                    "Une décision est déjà enregistrée pour cette ouverture. Elle est définitive."
                ) from None

    def paper_decisions(self, account_id: int) -> list[dict]:
        with self._open() as db:
            rows = db.execute(
                "SELECT execute_at, recorded_at, content FROM paper_decisions "
                "WHERE account_id = ? ORDER BY execute_at",
                (account_id,),
            )
            return [
                {"execute_at": row[0], "recorded_at": row[1], **json.loads(row[2])} for row in rows
            ]

    def add_agent_call(
        self, session: str, tool: str, arguments: str, duration_ms: int, error: str | None
    ) -> None:
        with self._open() as db:
            row = db.execute(
                "INSERT INTO agent_calls "
                "(created_at, session, tool, arguments, duration_ms, error) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (_now(), session, tool, arguments, duration_ms, error),
            )
            db.execute("DELETE FROM agent_calls WHERE id <= ?", (row.lastrowid - MAX_CALLS,))

    def agent_calls(self, limit: int) -> list[dict]:
        keys = ("id", "created_at", "session", "tool", "arguments", "duration_ms", "error")
        with self._open() as db:
            rows = db.execute(
                f"SELECT {', '.join(keys)} FROM agent_calls ORDER BY id DESC LIMIT ?", (limit,)
            )
            return [dict(zip(keys, row, strict=True)) for row in rows]

    def add_sprint(self, content: dict) -> dict:
        with self._open() as db:
            row = db.execute(
                "INSERT INTO sprints (created_at, content) VALUES (?, ?)",
                (_now(), json.dumps(content)),
            )
            number = row.lastrowid
        return self.sprint(number)

    def sprints(self) -> list[dict]:
        """Défis, le plus récent d'abord."""
        with self._open() as db:
            rows = db.execute(
                "SELECT id, created_at, stop_requested, ended_at, result, content "
                "FROM sprints ORDER BY id DESC"
            )
            return [
                {
                    "sprint_id": row[0],
                    "created_at": row[1],
                    "stop_requested": bool(row[2]),
                    "ended_at": row[3],
                    "result": json.loads(row[4]) if row[4] else None,
                    **json.loads(row[5]),
                }
                for row in rows
            ]

    def sprint(self, number: int) -> dict:
        for item in self.sprints():
            if item["sprint_id"] == number:
                return item
        raise UsageError(f"Défi inconnu : {number}")

    def stop_sprint(self, number: int) -> None:
        with self._open() as db:
            db.execute("UPDATE sprints SET stop_requested = 1 WHERE id = ?", (number,))

    def end_sprint(self, number: int, result: dict) -> dict:
        """Clôt un défi, une seule fois."""
        with self._open() as db:
            db.execute(
                "UPDATE sprints SET ended_at = ?, result = ? WHERE id = ? AND ended_at IS NULL",
                (_now(), json.dumps(result), number),
            )
        return self.sprint(number)

    def complete_sprint(self, number: int, report: dict) -> dict:
        """Ajoute le bilan écrit par le modèle, sans toucher aux chiffres."""
        result = {**report, **(self.sprint(number)["result"] or {})}
        with self._open() as db:
            db.execute("UPDATE sprints SET result = ? WHERE id = ?", (json.dumps(result), number))
        return self.sprint(number)

    def add_sprint_event(self, number: int, kind: str, content: dict) -> None:
        with self._open() as db:
            db.execute(
                "INSERT INTO sprint_events (sprint_id, kind, content) VALUES (?, ?, ?)",
                (number, kind, json.dumps(content)),
            )

    def sprint_events(self, number: int) -> list[dict]:
        with self._open() as db:
            rows = db.execute(
                "SELECT kind, content FROM sprint_events WHERE sprint_id = ? ORDER BY id", (number,)
            )
            return [{"kind": row[0], **json.loads(row[1])} for row in rows]

    def add_lesson(self, content: dict) -> int:
        with self._open() as db:
            row = db.execute(
                "INSERT INTO lessons (created_at, content) VALUES (?, ?)",
                (_now(), json.dumps(content)),
            )
            return row.lastrowid

    def lessons(self) -> list[dict]:
        """Leçons, la plus ancienne d'abord."""
        with self._open() as db:
            rows = db.execute("SELECT id, created_at, refused_at, content FROM lessons ORDER BY id")
            return [
                {
                    "lesson_id": row[0],
                    "created_at": row[1],
                    "refused_at": row[2],
                    **json.loads(row[3]),
                }
                for row in rows
            ]

    def refuse_lesson(self, number: int) -> None:
        """Refus de l'utilisateur, définitif."""
        with self._open() as db:
            changed = db.execute(
                "UPDATE lessons SET refused_at = ? WHERE id = ? AND refused_at IS NULL",
                (_now(), number),
            )
            if changed.rowcount == 0:
                raise UsageError(f"Leçon inconnue ou déjà refusée : {number}")

    def sprint_version(self) -> list[int]:
        with self._open() as db:
            return list(
                db.execute(
                    "SELECT (SELECT COUNT(*) FROM sprints), (SELECT COUNT(ended_at) FROM sprints), "
                    "(SELECT COALESCE(SUM(stop_requested), 0) FROM sprints), "
                    "(SELECT COALESCE(SUM(LENGTH(result)), 0) FROM sprints), "
                    "(SELECT COUNT(*) FROM sprint_events), "
                    "(SELECT COUNT(*) FROM lessons), (SELECT COUNT(refused_at) FROM lessons)"
                ).fetchone()
            )

    def version(self) -> list[int]:
        """Change dès qu'un run, une hypothèse, un rapport ou une décision change."""
        with self._open() as db:
            return list(
                db.execute(
                    "SELECT (SELECT COUNT(*) FROM runs), (SELECT COUNT(*) FROM hypotheses), "
                    "(SELECT COUNT(concluded_at) FROM hypotheses), "
                    "(SELECT COUNT(*) FROM reports), (SELECT COUNT(*) FROM paper_accounts), "
                    "(SELECT COUNT(stopped_at) FROM paper_accounts), "
                    "(SELECT COUNT(*) FROM paper_decisions)"
                ).fetchone()
            )

    def add_blind_market(self, symbol: str, interval: str, start_ms: int) -> int:
        with self._open() as db:
            row = db.execute(
                "INSERT INTO blind_markets (created_at, symbol, interval, start_ms) "
                "VALUES (?, ?, ?, ?)",
                (_now(), symbol, interval, start_ms),
            )
            return row.lastrowid

    def blind_market(self, number: int) -> dict:
        with self._open() as db:
            row = db.execute(
                "SELECT symbol, interval, start_ms FROM blind_markets WHERE id = ?", (number,)
            ).fetchone()
        if row is None:
            raise UsageError(f"Marché anonyme inconnu : {number}")
        return dict(zip(("symbol", "interval", "start"), row, strict=True))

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


def _hypothesis(db: sqlite3.Connection, hypothesis_id: int) -> dict:
    row = db.execute(
        "SELECT created_at, content, concluded_at, conclusion FROM hypotheses WHERE id = ?",
        (hypothesis_id,),
    ).fetchone()
    if row is None:
        raise UsageError(f"Hypothèse inconnue : {hypothesis_id}")
    runs = db.execute(
        "SELECT run_id, verdict, EXISTS (SELECT 1 FROM runs AS past "
        "WHERE past.config_key = runs.config_key AND past.created_at <= ?) "
        "FROM hypothesis_runs JOIN runs USING (run_id) "
        "WHERE hypothesis_id = ? ORDER BY hypothesis_runs.rowid",
        (row[0], hypothesis_id),
    )
    return {
        "hypothesis_id": hypothesis_id,
        "created_at": row[0],
        **json.loads(row[1]),
        "runs": [
            {"run_id": run_id, "verdict": verdict, "known_before": bool(known)}
            for run_id, verdict, known in runs
        ],
        "concluded_at": row[2],
        "conclusion": json.loads(row[3]) if row[3] else None,
    }


def _require_open(db: sqlite3.Connection, hypothesis_id: int) -> dict:
    hypothesis = _hypothesis(db, hypothesis_id)
    if hypothesis["conclusion"]:
        raise RefusedError(
            f"L'hypothèse {hypothesis_id} est déjà conclue. Écrivez-en une nouvelle pour tester."
        )
    return hypothesis


def _now() -> int:
    return int(time.time() * 1000)
