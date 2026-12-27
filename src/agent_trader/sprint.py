"""Défi court, en direct, avec de l'argent fictif et des prix réels (ADR 0013)."""

from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable
from pathlib import Path

import numpy as np

from . import learning
from .data import sources
from .engine import Costs, run_backtest
from .errors import DataError, LabError, RefusedError, UsageError
from .journal import Journal
from .model import Instrument
from .strategies import BuyAndHold, resolve

TOOLS = ("market", "buy", "sell", "wait", "review")
MODELS = ("haiku", "sonnet", "opus")
SYMBOL = "BTCUSDT"
MIN_MINUTES, MAX_MINUTES = 5, 120
MIN_CAPITAL, MAX_CAPITAL = 6.0, 10_000.0
MAX_GOAL, MAX_BUDGET = 1.0, 5.0
MAX_WAIT = 180
GRACE_SECONDS = 600
THINKING_SECONDS = 0.5  # plus vite, le modèle n'a pas pu lire la réponse précédente
WITNESSES = 100
MIN_REASON, MAX_REASON = 5, 600
COSTS = Costs(half_spread=0.0)  # l'écart réel entre achat et vente est déjà dans les prix lus

PROMPT = """\
Tu trades du Bitcoin en direct avec {capital:.2f} $ fictifs. Les prix sont réels, l'argent non.

Objectif : atteindre {target:.2f} $ ({goal:+.1%}) en {minutes} minutes, avec des trades courts.

Règles :
- Outils : market, buy, sell, wait, review.
- Tu es soit entièrement investi, soit entièrement en liquidités.
- Chaque aller-retour a un coût (round_trip_cost_percent). Un mouvement plus petit te fait perdre.
- Un seul outil par message : plusieurs attentes à la suite te rendent aveugle.
- Le temps passe vraiment. Entre deux regards, utilise wait, 60 à 180 secondes en général.
- Donne une raison courte et honnête, en français simple. Rester en liquidités est permis.
- Continue jusqu'à ce que finished soit vrai. Tu peux t'arrêter avant seulement si tu es en
  liquidités et que l'objectif est atteint.

{lessons}Quand c'est fini, appelle review une seule fois. Juge ton raisonnement, pas ta chance.
Ajoute une leçon seulement si elle est nouvelle, utile à un prochain défi, et vérifiable par une
mesure.

Ensuite, écris un bilan court en français simple : résultat, objectif atteint ou non, ce qui a
marché ou non. N'enjolive rien. Un défi aussi court ne prouve rien, ni en bien ni en mal."""


def create(
    journal: Journal, capital: float, goal: float, minutes: int, model: str, budget: float
) -> dict:
    """Prépare un défi ; `run` le lance."""
    limits = (
        ("capital", capital, MIN_CAPITAL, MAX_CAPITAL),
        ("objectif", goal, 0.001, MAX_GOAL),
        ("durée", minutes, MIN_MINUTES, MAX_MINUTES),
        ("budget", budget, 0.1, MAX_BUDGET),
    )
    for name, value, low, high in limits:
        if not low <= value <= high:
            raise UsageError(f"{name} : entre {low:g} et {high:g}, reçu {value:g}")
    if model not in MODELS:
        raise UsageError(f"Modèle inconnu : {model}. Choix : {', '.join(MODELS)}")
    if shutil.which("claude") is None:
        raise UsageError("La commande `claude` est introuvable : installez Claude Code.")
    active = next((item for item in journal.sprints() if item["ended_at"] is None), None)
    if active:
        limit = active["created_at"] / 1000 + active["minutes"] * 60 + GRACE_SECONDS
        if time.time() < limit:
            raise RefusedError("Un défi est déjà en cours.")
        journal.end_sprint(active["sprint_id"], {"error": "Interrompu"})
    return journal.add_sprint(
        {
            "symbol": SYMBOL,
            "capital": float(capital),
            "goal": float(goal),
            "minutes": int(minutes),
            "model": model,
            "budget": float(budget),
            "lessons": learning.assign(journal),
        }
    )


class Sprint:
    """Compte du défi. Son état est relu dans le journal, donc une coupure ne le perd pas."""

    def __init__(
        self,
        journal: Journal,
        sprint_id: int,
        fetch: sources.Fetch = sources.fetch_json,
        clock: Callable[[], float] = time.time,
        sleep: Callable[[float], None] = time.sleep,
        thinking: float = THINKING_SECONDS,
    ) -> None:
        self.journal, self.fetch, self.clock, self.sleep = journal, fetch, clock, sleep
        self.sprint = journal.sprint(sprint_id)
        self.busy = threading.Lock()
        self.thinking, self.answered = thinking, float("-inf")

    def market(self) -> dict:
        return self._alone(self._look, hurry=True)

    def wait(self, seconds: int, thought: str) -> dict:
        _check_reason(thought)
        return self._alone(self._wait, seconds, thought)

    def _alone(self, action: Callable[..., dict], *args, hurry: bool = False) -> dict:
        """Deux ordres simultanés dépenseraient deux fois le même argent."""
        if not self.busy.acquire(blocking=False):
            raise RefusedError("Un seul outil à la fois : attends la réponse précédente.")
        try:
            if not hurry and time.monotonic() - self.answered < self.thinking:
                raise RefusedError("Lis d'abord la réponse précédente : un seul outil par message.")
            return action(*args)
        finally:
            self.answered = time.monotonic()
            self.busy.release()

    def _wait(self, seconds: int, thought: str) -> dict:
        state = self._state()
        if not self._finished(state):
            self._record("thought", state, text=thought)
            self.sleep(max(0.0, min(seconds, self._left(state))))
        return self._look()

    def buy(self, reason: str) -> dict:
        return self._alone(self._order, "buy", reason)

    def sell(self, reason: str) -> dict:
        return self._alone(self._order, "sell", reason)

    def review(
        self, reasoning: str, explanation: str, lesson: str | None, measure: str | None
    ) -> dict:
        return self._alone(self._review, reasoning, explanation, lesson, measure)

    def _review(
        self, reasoning: str, explanation: str, lesson: str | None, measure: str | None
    ) -> dict:
        """Bilan de l'agent, une seule fois ; il ferme le défi aux ordres."""
        state = self._state()
        if state.get("reviewed"):
            raise RefusedError("Ton bilan est déjà enregistré.")
        if not self._finished(state) and (state["lots"] or state["cash"] < self._target()):
            raise RefusedError(
                "Le défi n'est pas fini : continue jusqu'à ce que finished soit vrai."
            )
        if reasoning not in learning.REASONING:
            raise UsageError(f"reasoning doit être l'un de : {', '.join(learning.REASONING)}")
        _check_reason(explanation)
        number = None
        if lesson:
            content = learning.check_lesson(self.journal, lesson, measure)
            number = self.journal.add_lesson({**content, "sprint_id": self.sprint["sprint_id"]})
        state = {**state, "reviewed": True}
        self._record("review", state, text=explanation, reasoning=reasoning, lesson_id=number)
        return {"recorded": True, "lesson_id": number}

    def finish(self) -> dict:
        """Vend ce qui reste, puis compare avec les mêmes minutes. Sans effet si déjà fini."""
        current = self.journal.sprint(self.sprint["sprint_id"])
        if current["ended_at"] is not None:
            return current
        state = self._state()
        if state["lots"]:
            state = self._fill("sell", "Fin du défi : vente automatique", state, forced=True)
        result = {key: state[key] for key in ("fees", "orders")}
        result["final"] = state["cash"]
        result["reached"] = state["cash"] >= self._target()
        try:
            result |= self._compare(state["started_at"])
        except LabError as error:
            result["comparison_error"] = str(error)
        return self.journal.end_sprint(self.sprint["sprint_id"], result)

    def _state(self) -> dict:
        events = self.journal.sprint_events(self.sprint["sprint_id"])
        if events:
            return events[-1]["state"]
        bid, ask = self._quote()
        instrument = sources.binance_instrument(self.sprint["symbol"], self.fetch)
        state = {
            "started_at": self.clock(),
            "base": (bid + ask) / 2,
            "lot_step": instrument.lot_step,
            "min_notional": instrument.min_notional,
            "cash": self.sprint["capital"],
            "lots": 0,
            "fees": 0.0,
            "orders": 0,
            "entry": None,
        }
        state["hold_lots"] = self._affordable(state, ask)
        self._record("start", state)
        return state

    def _target(self) -> float:
        return self.sprint["capital"] * (1 + self.sprint["goal"])

    def _left(self, state: dict) -> float:
        return max(0.0, state["started_at"] + self.sprint["minutes"] * 60 - self.clock())

    def _finished(self, state: dict) -> bool:
        current = self.journal.sprint(self.sprint["sprint_id"])
        stopped = current["stop_requested"] or current["ended_at"] is not None
        return stopped or bool(state.get("reviewed")) or self._left(state) == 0

    def _quote(self) -> tuple[float, float]:
        return sources.binance_quote(self.sprint["symbol"], self.fetch)

    def _affordable(self, state: dict, ask: float) -> int:
        price = ask * (1 + COSTS.impact) * (1 + COSTS.fee_rate)
        return math.floor(self.sprint["capital"] / price / state["lot_step"])

    def _order(self, side: str, reason: str) -> dict:
        _check_reason(reason)
        state = self._state()
        if self._finished(state):
            return self._look("Temps écoulé : ordre non passé.")
        if side == "buy" and state["lots"]:
            raise RefusedError("Tu es déjà investi.")
        if side == "sell" and not state["lots"]:
            raise RefusedError("Tu n'as rien à vendre.")
        self._fill(side, reason, state)
        return self._look("Ordre exécuté.")

    def _fill(self, side: str, reason: str, state: dict, forced: bool = False) -> dict:
        bid, ask = self._quote()
        lots, step = state["lots"], state["lot_step"]
        if side == "buy":
            price = ask * (1 + COSTS.impact)
            lots = math.floor(state["cash"] / (price * (1 + COSTS.fee_rate)) / step)
        else:
            price = bid * (1 - COSTS.impact)
        amount = lots * step * price
        if amount < state["min_notional"] and not forced:
            raise RefusedError(f"Ordre refusé : moins de {state['min_notional']:g} $.")
        fee = amount * COSTS.fee_rate
        cash = state["cash"] + (amount - fee if side == "sell" else -amount - fee)
        state = {
            **state,
            "cash": cash,
            "lots": lots if side == "buy" else 0,
            "entry": price if side == "buy" else None,
            "fees": state["fees"] + fee,
            "orders": state["orders"] + 1,
        }
        self._record(side, state, text=reason, amount=amount, fee=fee, **self._values(state, bid))
        return state

    def _values(self, state: dict, bid: float) -> dict:
        """Ce qui resterait en vendant maintenant, pour l'agent et pour « acheter et garder »."""
        net = state["lot_step"] * bid * (1 - COSTS.impact) * (1 - COSTS.fee_rate)
        bought = state["hold_lots"] * state["lot_step"] * state["base"]
        paid = bought * (1 + COSTS.impact) * (1 + COSTS.fee_rate)
        return {
            "value": state["cash"] + state["lots"] * net,
            "hold": self.sprint["capital"] - paid + state["hold_lots"] * net,
        }

    def _look(self, note: str | None = None) -> dict:
        state = self._state()
        finished = self._finished(state)
        bid, ask = self._quote()
        rows = sources.binance_minutes(self.sprint["symbol"], 30, self.fetch)
        values = self._values(state, bid)
        self._record("view", state, **values)

        def index(price: float) -> float:
            return round(price / state["base"] * 100, 4)

        cost = 2 * (COSTS.fee_rate + COSTS.impact) + (ask - bid) / ask
        columns = (rows.open, rows.high, rows.low, rows.close)
        ending = {}
        if finished and not state.get("reviewed"):
            ending = {
                "next": "Appelle review, une seule fois.",
                "known_lessons": [
                    {"text": item["text"], "status": item["status"]}
                    for item in learning.notebook(self.journal)
                ],
            }
        return {
            **ending,
            "note": note,
            "finished": finished,
            "minutes_left": round(self._left(state) / 60, 1),
            "value_if_sold_now": round(values["value"], 4),
            "goal": round(self._target(), 4),
            "position": "invested" if state["lots"] else "cash",
            "entry_index": state["entry"] and index(state["entry"]),
            "bid_index": index(bid),
            "ask_index": index(ask),
            "orders": state["orders"],
            "fees_paid": round(state["fees"], 4),
            "round_trip_cost_percent": round(cost * 100, 3),
            "candles_1m_open_high_low_close": [
                [index(float(value)) for value in row] for row in zip(*columns, strict=True)
            ],
        }

    def _compare(self, started_at: float) -> dict:
        """Mêmes minutes, même capital, mêmes coûts, par le moteur du labo."""
        minutes = max(2, math.ceil((self.clock() - started_at) / 60))
        candles = sources.binance_minutes(self.sprint["symbol"], minutes, self.fetch)
        rules = sources.binance_instrument(self.sprint["symbol"], self.fetch)
        instrument = Instrument(self.sprint["symbol"], rules.lot_step, rules.min_notional)

        def last(strategy) -> float:
            result = run_backtest(candles, strategy, instrument, COSTS, self.sprint["capital"])
            sale = 1 - (1 - COSTS.impact) * (1 - COSTS.fee_rate)  # comme l'agent, tout est vendu
            return float(result.equity[-1] * (1 - result.exposure[-1] * sale))

        others = [last(resolve("random", {"seed": seed})[0]) for seed in range(WITNESSES)]
        events = self.journal.sprint_events(self.sprint["sprint_id"])
        final = events[-1]["state"]["cash"]
        return {
            "hold": next((e["hold"] for e in reversed(events) if "hold" in e), last(BuyAndHold())),
            "random_median": float(np.median(others)),
            "random_beaten": sum(final > other for other in others),
            "random_ahead": sum(other > final for other in others),
            "random_count": WITNESSES,
            "random_reached": sum(other >= self._target() for other in others),
        }

    def _record(self, kind: str, state: dict, **details) -> None:
        self.journal.add_sprint_event(
            self.sprint["sprint_id"], kind, {"time": self.clock(), "state": state, **details}
        )


def _check_reason(text: str) -> None:
    if not MIN_REASON <= len(text.strip()) <= MAX_REASON:
        raise UsageError(f"Raison : entre {MIN_REASON} et {MAX_REASON} caractères.")


def _lessons(journal: Journal, item: dict) -> str:
    given = (item.get("lessons") or {}).get("given", [])
    texts = [f"- {row['text']}\n" for row in journal.lessons() if row["lesson_id"] in given]
    if not texts:
        return ""
    return f"Notes de tes défis précédents, à suivre si elles s'appliquent :\n{''.join(texts)}\n"


def run(journal: Journal, home: Path, sprint_id: int, poll_seconds: float = 2.0) -> dict:
    """Lance Claude Code avec les seuls outils du défi, attend, puis clôt."""
    item = journal.sprint(sprint_id)
    prompt = PROMPT.format(
        **{**item, "lessons": _lessons(journal, item)}, target=item["capital"] * (1 + item["goal"])
    )
    server = {
        "command": sys.executable,
        "args": ["-m", "agent_trader.cli", "sprint", "serve", str(sprint_id)],
        "env": {"AGENT_TRADER_HOME": str(home.resolve())},
    }
    tools = [f"mcp__defi__{name}" for name in TOOLS]
    limit = time.monotonic() + item["minutes"] * 60 + GRACE_SECONDS / 2
    report: dict = {}
    with tempfile.TemporaryDirectory(prefix="agent-trader-") as folder:
        config = Path(folder) / "mcp.json"
        config.write_text(json.dumps({"mcpServers": {"defi": server}}), "utf-8")
        command = ["claude", "-p", prompt, "--model", item["model"]]
        command += ["--strict-mcp-config", "--mcp-config", str(config), "--tools", ""]
        command += ["--allowedTools", *tools, "--max-budget-usd", str(item["budget"])]
        command += ["--no-session-persistence", "--output-format", "json"]
        with (Path(folder) / "out.json").open("w+", encoding="utf-8") as output:
            process = subprocess.Popen(
                command,
                cwd=folder,
                stdin=subprocess.DEVNULL,
                stdout=output,
                stderr=subprocess.DEVNULL,
                env={**os.environ, "MCP_TOOL_TIMEOUT": str((MAX_WAIT + 60) * 1000)},
            )
            while process.poll() is None:
                if journal.sprint(sprint_id)["stop_requested"] or time.monotonic() > limit:
                    process.terminate()
                    try:
                        process.wait(10)
                    except subprocess.TimeoutExpired:
                        process.kill()
                    break
                time.sleep(poll_seconds)
            process.wait()
            output.seek(0)
            try:
                answer = json.loads(output.read())
                report = {"summary": answer.get("result"), "cost_usd": answer["total_cost_usd"]}
            except (ValueError, KeyError, TypeError, AttributeError):
                report = {"summary": None, "cost_usd": None}
    if not journal.sprint_events(sprint_id):
        ended = journal.end_sprint(sprint_id, {"error": "Claude n'a jamais regardé le marché."})
    else:
        ended = _finish_with_retries(Sprint(journal, sprint_id))
    return journal.complete_sprint(ended["sprint_id"], report)


def _finish_with_retries(sprint: Sprint, tries: int = 5) -> dict:
    for attempt in range(tries):
        try:
            return sprint.finish()
        except DataError:
            if attempt == tries - 1:
                raise
            time.sleep(10)
    raise AssertionError


def launch(home: Path, sprint_id: int) -> None:
    """Lance `run` dans un processus à part : fermer l'interface n'arrête pas le défi."""
    subprocess.Popen(
        [sys.executable, "-m", "agent_trader.cli", "sprint", "run", str(sprint_id)],
        env={**os.environ, "AGENT_TRADER_HOME": str(home.resolve())},
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
