"""Interface locale (ADR 0012). Elle affiche et transmet ; `lab.py` décide et calcule."""

from __future__ import annotations

import json
import secrets
import sys
import threading
import time
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files

from . import learning, paper, sprint
from .analysis import lived_years
from .errors import DataError, LabError, UsageError
from .lab import Lab
from .model import DAY_MS
from .report import DECISIONS, render

HOST = "127.0.0.1"
OWNER = "user"
MARKET = "BTCUSDT"
MAX_BODY = 10_000
CALLS, RUNS, SPRINTS = 150, 30, 10
ASSETS = {
    "/app.js": ("app.js", "text/javascript"),
    "/chart.js": ("chart.js", "text/javascript"),
    "/app.css": ("app.css", "text/css"),
}
POLICY = (
    "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
    "img-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)


class WebUI:
    """Réponses de l'interface, sans HTTP."""

    def __init__(self, lab: Lab) -> None:
        self.lab = lab
        self.token = secrets.token_urlsafe(24)
        self._lock = threading.Lock()
        self._cached: tuple[str, dict] | None = None

    def pulse(self) -> dict:
        """Léger : appelé toutes les deux secondes."""
        return {
            "version": self._version(),
            "calls": self.lab.journal.agent_calls(CALLS),
            "sprint": self.lab.journal.sprint_version(),
        }

    def sprints(self) -> dict:
        """Défis récents. L'état interne, qui contient le vrai prix, ne sort pas."""
        journal = self.lab.journal
        items = journal.sprints()[:SPRINTS]
        for item in items:
            item["events"] = [
                {key: value for key, value in event.items() if key != "state"}
                for event in journal.sprint_events(item["sprint_id"])
            ]
        return {
            "models": sprint.MODELS,
            "items": items,
            "lessons": learning.notebook(journal),
        }

    def state(self) -> dict:
        version = self._version()
        with self._lock:
            if self._cached is None or self._cached[0] != version:
                self._cached = (version, self._state())
            return {"version": version, **self._cached[1]}

    def _version(self) -> str:
        paths = sorted(self.lab.store.root.glob("*.npz"))
        changes = [path.stat().st_mtime_ns for path in paths]
        hour = int(time.time() // 3600)  # l'âge des données change même sans nouvelle donnée
        return json.dumps([hour, self.lab.journal.version(), changes])

    def _state(self) -> dict:
        journal = self.lab.journal
        return {
            "agent": self._account("agent"),
            "learner": self._account("learner"),
            "user": self._account(OWNER),
            "market": self._market(),
            "trials": journal.trial_count(),
            "hypotheses": journal.hypotheses(),
            "runs": [
                {
                    **{key: run[key] for key in ("run_id", "symbol", "interval", "strategy")},
                    "params": run["params"],
                    "total_return": run["result"]["total_return"],
                    "hold_return": run["benchmark"]["total_return"],
                    "verdict": run["comparison"] and run["comparison"]["verdict"],
                }
                for run in journal.runs()[:RUNS]
            ],
            "reports": [
                {
                    "report_id": item["report_id"],
                    "created_at": item["created_at"],
                    "question": item["question"],
                    "decision": DECISIONS[item["decision"]],
                    "text": render(item),
                }
                for item in journal.reports()
            ],
        }

    def _account(self, owner: str) -> dict | None:
        return self.lab.paper_status(owner) if self.lab.journal.paper_accounts(owner) else None

    def _market(self) -> dict | None:
        """Historique avant le coffre, une bougie par semaine ; aujourd'hui reste grossier."""
        try:
            candles = self.lab.visible_candles(MARKET, paper.INTERVAL, None, sys.maxsize)
            today = self.lab.today(MARKET, paper.INTERVAL)
        except DataError:
            return None
        weekly = slice((len(candles) - 1) % 7, None, 7)
        return {
            "symbol": MARKET,
            "today": today,
            "lived_years": lived_years(candles),
            "history": [
                [int(opened) + DAY_MS, float(close)]
                for opened, close in zip(
                    candles.open_time[weekly], candles.close[weekly], strict=True
                )
            ],
        }

    def act(self, name: str, body: dict) -> dict:
        """Actions de l'utilisateur, sur son seul compte."""
        if name == "sync":
            return {"added": self.lab.sync(MARKET, paper.INTERVAL)["added"]}
        if name == "start":
            return self.lab.start_paper(MARKET, _number(body, "capital"), OWNER)
        if name == "stop":
            self.lab.stop_paper(OWNER)
            return {"stopped": True}
        if name == "decide":
            reason = body.get("reason")
            if not isinstance(reason, str):
                raise UsageError("Écrivez votre raison.")
            exposure = None if body.get("exposure") is None else _number(body, "exposure")
            self.lab.sync(MARKET, paper.INTERVAL)
            return self.lab.decide_paper(
                exposure, _number(body, "probability_up"), reason.strip(), OWNER
            )
        if name == "sprint_start":
            item = sprint.create(
                self.lab.journal,
                _number(body, "capital"),
                _number(body, "goal"),
                int(_number(body, "minutes")),
                str(body.get("model")),
                _number(body, "budget"),
            )
            sprint.launch(self.lab.home, item["sprint_id"])
            return {"sprint_id": item["sprint_id"], "minutes": item["minutes"]}
        if name == "sprint_stop":
            self.lab.journal.stop_sprint(int(_number(body, "sprint_id")))
            return {"stopped": True}
        if name == "lesson_refuse":
            self.lab.journal.refuse_lesson(int(_number(body, "lesson_id")))
            return {"refused": True}
        raise UsageError(f"Action inconnue : {name}")


def _number(body: dict, name: str) -> float:
    value = body.get(name)
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise UsageError(f"{name} : nombre attendu")
    return float(value)


def create_server(lab: Lab, port: int) -> ThreadingHTTPServer:
    ui = WebUI(lab)
    root = files(__package__) / "ui"
    page = (root / "index.html").read_text("utf-8").replace("@@TOKEN@@", ui.token)
    actions = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if not self._local():
                return
            if self.path == "/":
                self._send(HTTPStatus.OK, "text/html", page.encode())
            elif self.path in ASSETS:
                name, kind = ASSETS[self.path]
                self._send(HTTPStatus.OK, kind, (root / name).read_bytes())
            elif self.path == "/api/pulse" and self._allowed():
                self._json(ui.pulse)
            elif self.path == "/api/state" and self._allowed():
                self._json(ui.state)
            elif self.path == "/api/sprints" and self._allowed():
                self._json(ui.sprints)
            elif not self.path.startswith("/api/"):
                self._send(HTTPStatus.NOT_FOUND, "text/plain", b"")

        def do_POST(self) -> None:
            if not self._local() or not self._allowed():
                return
            length = int(self.headers.get("Content-Length") or 0)
            if not 0 <= length <= MAX_BODY:
                self._send(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "text/plain", b"")
                return
            try:
                body = json.loads(self.rfile.read(length) or b"{}")
            except ValueError:
                body = None
            if not isinstance(body, dict):
                self._send(HTTPStatus.BAD_REQUEST, "text/plain", b"")
                return
            with actions:
                self._json(lambda: ui.act(self.path.removeprefix("/api/"), body))

        def _local(self) -> bool:
            port = self.server.server_address[1]
            if self.headers.get("Host") in (f"{HOST}:{port}", f"localhost:{port}"):
                return True
            self._send(HTTPStatus.FORBIDDEN, "text/plain", b"")
            return False

        def _allowed(self) -> bool:
            if secrets.compare_digest(self.headers.get("X-Lab-Token", "").encode(), token):
                return True
            self._send(HTTPStatus.FORBIDDEN, "text/plain", b"")
            return False

        def _json(self, produce) -> None:
            try:
                status, payload = HTTPStatus.OK, produce()
            except LabError as error:
                status, payload = HTTPStatus.CONFLICT, {"error": str(error)}
            self._send(status, "application/json", json.dumps(payload).encode())

        def _send(self, status: HTTPStatus, kind: str, content: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", f"{kind}; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Security-Policy", POLICY)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(content)

        def log_message(self, format: str, *args) -> None:
            pass

    token = ui.token.encode()
    try:
        server = ThreadingHTTPServer((HOST, port), Handler)
    except OSError as error:
        raise UsageError(
            f"Port {port} déjà pris. L'interface est peut-être déjà ouverte ; sinon : "
            "trader ui --port 8766"
        ) from error
    server.daemon_threads = True
    server.ui = ui
    server.token = ui.token
    return server


def serve(lab: Lab, port: int, open_browser: bool = True) -> None:
    server = create_server(lab, port)
    address = f"http://{HOST}:{server.server_address[1]}"
    print(f"Interface : {address}\nCtrl+C pour la fermer.", file=sys.stderr, flush=True)
    threading.Thread(target=server.ui.state, daemon=True).start()  # prêt avant la page
    if open_browser:
        threading.Thread(target=webbrowser.open, args=(address,), daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
