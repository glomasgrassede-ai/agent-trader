"""Cas d'usage du labo : synchroniser, tester, comparer, ouvrir le coffre."""

from __future__ import annotations

import hashlib
import json
import math
import os
import sys
import time
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import numpy as np

from . import ENGINE_VERSION, blind, paper, report
from .analysis import current_state, lived_years, market_state
from .data import quality, sources
from .data.store import CandleStore
from .engine import Backtest, Costs, run_backtest
from .errors import DataError, RefusedError, UsageError
from .journal import Journal
from .learning import REASONING
from .metrics import VERDICTS, compare, summarize
from .model import DAY_MS, Candles, Instrument
from .robustness import (
    WARNINGS,
    by_period,
    luck_check,
    neighbours,
    one_year_risk,
    warnings,
    worst_drops,
)
from .strategies import BuyAndHold, Strategy, resolve

VAULT_DAYS = 365
OUTCOMES = ("supported", "refuted", "inconclusive")
MAX_TEXT = 2000
MAX_CITED_RUNS = 4
STALE_DAYS = 2


@dataclass(frozen=True)
class Request:
    symbol: str
    strategy: str
    params: Mapping[str, float]
    interval: str = "1d"
    capital: float = 10.0
    costs: Costs = Costs()
    start: int | None = None
    end: int | None = None
    seed: int = 42


def default_home() -> Path:
    if custom := os.environ.get("AGENT_TRADER_HOME"):
        return Path(custom).expanduser()
    base = os.environ.get("XDG_DATA_HOME") or "~/.local/share"
    return Path(base).expanduser() / "agent-trader"


def _check_text(name: str, text: str) -> None:
    if not 10 <= len(text.strip()) <= MAX_TEXT:
        raise UsageError(f"{name} doit contenir entre 10 et {MAX_TEXT} caractères")


class Lab:
    def __init__(self, home: Path | None = None, fetch: sources.Fetch = sources.fetch_json) -> None:
        self.home = home or default_home()
        self.fetch = fetch
        self.store = CandleStore(self.home / "candles")
        self.journal = Journal(self.home / "journal.sqlite")

    def sync(self, symbol: str, interval: str) -> dict:
        if blind.is_blind(symbol):
            raise RefusedError("Un marché anonyme ne se synchronise pas.")
        added = self.store.sync(symbol, interval, self.fetch)
        candles, _ = self.store.load(symbol, interval)
        last_day = (int(candles.open_time[-1]) + candles.step_ms) // DAY_MS * DAY_MS
        self.journal.fix_vault(last_day - VAULT_DAYS * DAY_MS)
        return {"added": added, **self.describe(symbol, interval)}

    def describe(self, symbol: str, interval: str) -> dict:
        candles, instrument = self.store.load(symbol, interval)
        holes = quality.gaps(candles)
        return {
            "symbol": symbol,
            "interval": interval,
            "candles": len(candles),
            "start": int(candles.open_time[0]),
            "end": int(candles.open_time[-1]) + candles.step_ms,
            "gaps": len(holes),
            "missing_candles": sum(hole["missing"] for hole in holes),
            "largest_gap": max(holes, key=lambda hole: hole["missing"], default=None),
            "lot_step": instrument.lot_step,
            "min_notional": instrument.min_notional,
            "fingerprint": candles.fingerprint(),
        }

    def check(self, symbol: str) -> dict:
        candles, _ = self.store.load(symbol, "1d")
        other = sources.kraken_daily(symbol, self.fetch)
        return {"symbol": symbol, "against": "kraken", **quality.cross_check(candles, other)}

    def markets(self) -> list[dict]:
        return [self.describe(symbol, interval) for symbol, interval in self.store.available()]

    def visible_candles(self, symbol: str, interval: str, end: int | None, limit: int) -> Candles:
        """Les dernières bougies avant `end`, sans jamais entrer dans le coffre."""
        candles, _ = self.store.load(symbol, interval)
        vault_start = self.vault_start()
        visible = candles.before(vault_start if end is None else min(end, vault_start))
        return visible.slice(max(0, len(visible) - limit), len(visible))

    def analyze(self, symbol: str, interval: str, end: int | None = None) -> dict:
        """Décrit le marché avant `end`, au plus tard à la veille du coffre.

        Sans `end`, ajoute `today` : l'état actuel, volontairement grossier (ADR 0009)."""
        candles = self.visible_candles(symbol, interval, end, limit=sys.maxsize)
        today = self.today(symbol, interval) if end is None else None
        return {"symbol": symbol, "interval": interval, **market_state(candles), "today": today}

    def today(self, symbol: str, interval: str) -> dict | None:
        if blind.is_blind(symbol):
            return None
        candles, _ = self.store.load(symbol, interval)
        state = current_state(candles, self.vault_start())
        age = (time.time() * 1000 - state["as_of"]) / DAY_MS
        return {**state, "age_days": round(age, 1), "stale": age > STALE_DAYS}

    def write_report(
        self,
        question: str,
        decision: str,
        confidence: float,
        run_ids: Sequence[str],
        texts: Mapping[str, str],
    ) -> dict:
        """Rapport vérifié et gardé au journal ; les chiffres viennent des runs cités (ADR 0010)."""
        if decision not in report.DECISIONS:
            raise UsageError(f"decision doit être l'une de : {', '.join(report.DECISIONS)}")
        if not 0 <= confidence <= 1:
            raise UsageError("confidence doit être entre 0 et 1")
        if set(texts) != set(report.SECTIONS):
            raise UsageError(f"Sections attendues : {', '.join(report.SECTIONS)}")
        for name, text in {"question": question, **texts}.items():
            _check_text(name, text)
        if not question.replace("\n", " ").isprintable():
            raise UsageError("question : caractère de contrôle interdit.")
        if not 1 <= len(set(run_ids)) == len(run_ids) <= MAX_CITED_RUNS:
            raise UsageError(f"Citez de 1 à {MAX_CITED_RUNS} runs différents")
        runs = [self.journal.run(run_id) for run_id in run_ids]
        if len({(run["symbol"], run["capital"]) for run in runs}) > 1:
            raise UsageError("Les runs cités doivent porter sur le même marché et le même capital")
        if any(run["comparison"] is None for run in runs):
            raise RefusedError(
                "Un run cité couvre moins de 180 jours : trop court pour un rapport."
            )

        symbol, interval = runs[0]["symbol"], runs[0]["interval"]
        today = self.today(symbol, interval)
        if today and today["stale"]:
            raise DataError(
                f"Données vieilles de {today['age_days']:.0f} jours : synchronisez {symbol} "
                f"{interval} avant d'écrire un rapport."
            )
        critiques = [self.robustness(run_id) for run_id in run_ids]
        if decision == "paper_trade" and not any(
            run["comparison"]["verdict"] == "above" and critique["luck_check"]["passes"]
            for run, critique in zip(runs, critiques, strict=True)
        ):
            raise RefusedError(
                "Aucun run cité ne montre un avantage qui dépasse la chance (luck_check). "
                "Choisissez do_nothing ou keep_researching."
            )
        followed = today and today["what_followed_before_vault"]["same_trend"]
        visible = self.visible_candles(symbol, interval, None, limit=sys.maxsize)
        lived, capital = lived_years(visible), runs[0]["capital"]
        figures = report.market_figures(followed) | report.lived_figures(lived, capital)
        cited = []
        for index, (run, critique) in enumerate(zip(runs, critiques, strict=True), 1):
            values = report.run_figures(run, critique)
            figures |= {f"r{index}.{name}": value for name, value in values.items()}
            keys = ("run_id", "strategy", "params", "interval", "start", "end")
            cited.append(
                {
                    **{key: run[key] for key in keys},
                    "verdict": run["comparison"]["verdict"],
                    "warnings": [item["text"] for item in critique["warnings"]],
                    "figures": values,
                }
            )
        filled = {name: report.fill(name, text, figures, symbol) for name, text in texts.items()}
        return self.journal.add_report(
            {
                "symbol": symbol,
                "question": " ".join(question.split()),
                "decision": decision,
                "confidence": confidence,
                "today": today,
                "capital": capital,
                "lived_years": lived,
                "runs": cited,
                "texts": filled,
            }
        )

    def create_blind(self, interval: str, rng: np.random.Generator | None = None) -> str:
        """Cache un extrait d'un vrai marché, choisi au hasard, sous un nom neutre."""
        rng = rng or np.random.default_rng()
        symbols = [
            symbol
            for symbol, available in self.store.available()
            if available == interval and not blind.is_blind(symbol)
        ]
        if not symbols:
            raise DataError(f"Aucun marché réel en {interval}. Lancez d'abord : trader data sync")
        source = symbols[int(rng.integers(len(symbols)))]
        candles = self.visible_candles(source, interval, None, limit=sys.maxsize)
        hidden, instrument, start = blind.anonymize(candles, blind.PREFIX, rng)
        name = f"{blind.PREFIX}{self.journal.add_blind_market(source, interval, start):02d}"
        self.store.save(replace(hidden, symbol=name), replace(instrument, symbol=name))
        return name

    def reveal_blind(self, name: str) -> dict:
        number = name.removeprefix(blind.PREFIX)
        if not blind.is_blind(name) or not number.isdigit():
            raise UsageError(f"Nom attendu : {blind.PREFIX}01, reçu : {name}")
        source = self.journal.blind_market(int(number))
        candles, _ = self.store.load(name, source["interval"])
        length = int(candles.open_time[-1] - candles.open_time[0]) + candles.step_ms
        return {"name": name, **source, "end": source["start"] + length}

    def propose(
        self, statement: str, expected: str, confidence: float, reasoning: str, refuted_if: str
    ) -> dict:
        """Enregistre une hypothèse avant tout test ; elle ne se modifie plus."""
        if expected not in VERDICTS:
            raise UsageError(f"expected doit être l'un de : {', '.join(VERDICTS)}")
        if not 0 <= confidence <= 1:
            raise UsageError("confidence doit être entre 0 et 1")
        texts = {"statement": statement, "reasoning": reasoning, "refuted_if": refuted_if}
        for name, text in texts.items():
            _check_text(name, text)
        return self.journal.add_hypothesis(
            {**texts, "expected": expected, "confidence": confidence}
        )

    def conclude(self, hypothesis_id: int, outcome: str, explanation: str) -> dict:
        if outcome not in OUTCOMES:
            raise UsageError(f"outcome doit être l'un de : {', '.join(OUTCOMES)}")
        _check_text("explanation", explanation)
        hypothesis = self.journal.hypothesis(hypothesis_id)
        if outcome == "supported" and hypothesis["expected"] == "above":
            self._require_more_than_luck(hypothesis)
        return self.journal.conclude(hypothesis_id, outcome, explanation)

    def _require_more_than_luck(self, hypothesis: dict) -> None:
        trials = self.journal.trial_count()
        fresh = [
            self.journal.run(run["run_id"])["comparison"]
            for run in hypothesis["runs"]
            if run["verdict"] == "above" and not run["known_before"]
        ]
        if fresh and not any(luck_check(comparison, trials)["passes"] for comparison in fresh):
            raise RefusedError(
                f"Avec {trials} essais dans ce labo, ce résultat peut venir du hasard. "
                "Concluez par inconclusive."
            )

    def robustness(self, run_id: str) -> dict:
        """Critique un run du journal. Les réglages voisins sont résumés, jamais détaillés :
        les montrer un par un reviendrait à offrir des essais non comptés."""
        run = self.journal.run(run_id)
        candles, _ = self.store.load(run["symbol"], run["interval"])
        candles = candles.before(run["end"])
        if run["engine_version"] != ENGINE_VERSION:
            raise UsageError("Run d'une ancienne version du moteur : relancez d'abord ce test.")
        if candles.fingerprint() != run["data_fingerprint"]:
            raise DataError("Les données de ce run ont changé : relancez d'abord ce test.")
        instrument, costs = Instrument(**run["instrument"]), Costs(**run["costs"])
        first = int(np.searchsorted(candles.open_time, run["start"]))

        def simulate(strategy: Strategy, multiplier: float = 1) -> Backtest:
            scaled = Costs(*(value * multiplier for value in vars(costs).values()))
            return run_backtest(candles, strategy, instrument, scaled, run["capital"], first)

        def advantage(
            params: Mapping[str, float], reference: Backtest, multiplier=1
        ) -> dict | None:
            strategy, _ = resolve(run["strategy"], params)
            return compare(simulate(strategy, multiplier), reference, run["seed"])

        strategy, params = resolve(run["strategy"], run["params"])
        result, benchmark = simulate(strategy), simulate(BuyAndHold())
        comparison = compare(result, benchmark, run["seed"])
        luck = luck_check(comparison, self.journal.trial_count())
        periods = by_period(result, benchmark)
        around, by_cost = [], []
        if comparison:
            around = [
                advantage(item, benchmark)["annual_advantage"]["p50"]
                for item in neighbours(run["strategy"], params)
            ]
            for multiplier in (2, 3):
                reference = simulate(BuyAndHold(), multiplier)
                scaled = advantage(params, reference, multiplier)["annual_advantage"]["p50"]
                by_cost.append({"multiplier": multiplier, "advantage_p50": scaled})
        codes = warnings(
            comparison, luck, periods, around, by_cost[0]["advantage_p50"] if by_cost else None
        )
        return {
            "run_id": run_id,
            "advantage_p50": comparison and comparison["annual_advantage"]["p50"],
            "luck_check": luck,
            "periods": periods,
            "neighbours": {
                "count": len(around),
                "advantage_p50_min": min(around),
                "advantage_p50_median": float(np.median(around)),
                "advantage_p50_max": max(around),
            }
            if around
            else None,
            "costs": by_cost,
            "worst_market_drops": worst_drops(result, benchmark),
            "one_year_risk": {
                "strategy": one_year_risk(result, run["seed"]),
                "benchmark": one_year_risk(benchmark, run["seed"]),
            },
            "warnings": [{"code": code, "text": WARNINGS[code]} for code in codes],
        }

    def backtest(self, request: Request, hypothesis_id: int | None = None) -> dict:
        """Teste hors du coffre et inscrit l'essai au journal."""
        if hypothesis_id is not None:
            self.journal.require_open_hypothesis(hypothesis_id)
        candles, instrument = self.store.load(request.symbol, request.interval)
        vault_start = self.vault_start()
        end = vault_start if request.end is None else request.end
        if end > vault_start:
            raise RefusedError(
                "La période demandée entre dans le coffre. "
                "Il ne s'ouvre qu'une fois, avec : trader vault open"
            )
        result = self._evaluate(request, candles.before(end), instrument, request.start)
        keys = ("strategy", "params", "symbol", "interval", "start", "end")
        config = [result[key] for key in keys]
        self.journal.record(json.dumps(config, sort_keys=True), result, hypothesis_id)
        trials = self.journal.trial_count()
        luck = luck_check(result["comparison"], trials)
        return {**result, "trials": trials, "luck_check": luck}

    def open_vault(self, request: Request) -> dict:
        """Juge une seule stratégie, une seule fois, sur la période gardée secrète."""
        vault = self._vault()
        if vault["opened_at"] is not None:
            raise RefusedError(
                "Le coffre a déjà été ouvert. Son résultat reste lisible avec : trader vault status"
            )
        candles, instrument = self.store.load(request.symbol, request.interval)
        candles = candles.before(vault["start"] + VAULT_DAYS * DAY_MS)
        result = self._evaluate(request, candles, instrument, vault["start"])
        self.journal.open_vault(result)
        return {**result, "trials": self.journal.trial_count()}

    def start_paper(self, symbol: str, capital: float, owner: str = "agent") -> dict:
        """Ouvre un compte fictif, qui commence à la prochaine ouverture (ADR 0011)."""
        if blind.is_blind(symbol):
            raise UsageError("Un marché anonyme n'a pas de prix en direct.")
        if owner not in paper.OWNERS:
            raise UsageError(f"owner doit être l'un de : {', '.join(paper.OWNERS)}")
        if not (math.isfinite(capital) and capital > 0):
            raise UsageError("Le capital doit être positif")
        self.sync(symbol, paper.INTERVAL)
        _, instrument = self.store.load(symbol, paper.INTERVAL)
        now = sources.binance_time(self.fetch)
        content = {
            "owner": owner,
            "symbol": symbol,
            "capital": float(capital),
            "start": paper.next_open(now),
            "costs": asdict(Costs()),
            "instrument": asdict(instrument),
            "engine_version": ENGINE_VERSION,
            "seed": Request.seed,
        }
        return self.journal.add_paper_account(content, now)

    def stop_paper(self, owner: str = "agent") -> dict:
        account = self._active_account(owner)
        self.journal.stop_paper_account(account["account_id"], sources.binance_time(self.fetch))
        return self.paper_status(owner)

    def decide_paper(
        self,
        exposure: float | None,
        probability_up: float,
        reason: str,
        owner: str = "agent",
        review: dict | None = None,
    ) -> dict:
        """Enregistre une décision définitive, exécutée à la prochaine ouverture."""
        if owner not in paper.OWNERS:
            raise UsageError(f"owner doit être l'un de : {', '.join(paper.OWNERS)}")
        if exposure is not None and not 0 <= exposure <= 1:
            raise UsageError("exposure doit être entre 0 et 1, ou absent pour ne rien changer")
        if not 0 <= probability_up <= 1:
            raise UsageError("probability_up doit être entre 0 et 1")
        _check_text("reason", reason)
        account = self._active_account(owner)
        candles, _ = self.store.load(account["symbol"], paper.INTERVAL)
        now = sources.binance_time(self.fetch)
        execute_at = paper.next_open(now)
        if int(candles.open_time[-1]) + 2 * DAY_MS < execute_at:
            raise DataError(
                f"La dernière bougie manque : synchronisez {account['symbol']} 1d, relisez le "
                "compte, puis décidez."
            )
        content = {"exposure": exposure, "probability_up": probability_up, "reason": reason}
        if owner in paper.AGENTS:
            decisions = self.journal.paper_decisions(account["account_id"])
            due = paper.to_review(decisions, candles)
            self._check_review(review, due)
            if review:
                content["review"] = {**review, "of": due}
        self.journal.add_paper_decision(account["account_id"], execute_at, now, content)
        return {"execute_at": execute_at, "recorded_at": now, **content}

    def paper_status(self, owner: str = "agent") -> dict:
        """Compte actif, ou le dernier arrêté, rejoué par le moteur."""
        accounts = self.journal.paper_accounts(owner)
        if not accounts:
            raise DataError("Aucun compte fictif. L'utilisateur l'ouvre avec : trader paper start")
        account = accounts[0]
        candles, _ = self.store.load(account["symbol"], paper.INTERVAL)
        if account["stopped_at"] is not None:
            candles = candles.before(account["stopped_at"])
        as_of = int(candles.open_time[-1]) + DAY_MS
        decisions = self.journal.paper_decisions(account["account_id"])
        keys = ("account_id", "symbol", "capital", "start", "stopped_at", "engine_version")
        return {
            **{key: account[key] for key in keys},
            "min_notional": account["instrument"]["min_notional"],
            "accounts_so_far": len(accounts),
            "as_of": as_of,
            "today": self.today(account["symbol"], paper.INTERVAL),
            **paper.replay(account, decisions, candles),
            "hypotheses": self._hypothesis_calibration(),
        }

    def _check_review(self, review: dict | None, due: int | None) -> None:
        """Une prévision échue se juge avant de décider à nouveau (ADR 0014)."""
        if due is None:
            if review:
                raise UsageError("Aucune prévision à relire : laissez le bilan vide.")
            return
        if review is None:
            raise UsageError(
                "La prévision indiquée par to_review est échue : ajoutez past_reasoning et "
                "past_review à la décision."
            )
        if review["reasoning"] not in REASONING:
            raise UsageError(f"past_reasoning doit être l'un de : {', '.join(REASONING)}")
        _check_text("past_review", review["text"])

    def _active_account(self, owner: str) -> dict:
        accounts = self.journal.paper_accounts(owner)
        if not accounts or accounts[0]["stopped_at"] is not None:
            raise RefusedError(
                "Aucun compte fictif actif. L'utilisateur l'ouvre avec : trader paper start"
            )
        return accounts[0]

    def _hypothesis_calibration(self) -> dict:
        """Confiance annoncée face aux conclusions ; `inconclusive` ne juge pas l'agent."""
        judged = {"supported": True, "refuted": False}
        return paper.calibration(
            [
                (item["confidence"], judged[item["conclusion"]["outcome"]])
                for item in self.journal.hypotheses()
                if item["conclusion"] and item["conclusion"]["outcome"] in judged
            ]
        )

    def vault_start(self) -> int:
        return self._vault()["start"]

    def _vault(self) -> dict:
        vault = self.journal.vault()
        if vault is None:
            raise DataError("Aucune donnée. Lancez d'abord : trader data sync BTCUSDT")
        return vault

    def _evaluate(
        self, request: Request, candles: Candles, instrument: Instrument, start: int | None
    ) -> dict:
        strategy, params = resolve(request.strategy, request.params)
        first = 0 if start is None else int(np.searchsorted(candles.open_time, start))
        if first >= len(candles):
            raise DataError("Aucune bougie dans la période demandée")
        setup = (instrument, request.costs, request.capital, first)
        result = run_backtest(candles, strategy, *setup)
        benchmark = run_backtest(candles, BuyAndHold(), *setup)
        inputs = {
            "engine_version": ENGINE_VERSION,
            "data_fingerprint": candles.fingerprint(),
            "symbol": request.symbol,
            "interval": request.interval,
            "strategy": request.strategy,
            "params": params,
            "capital": float(request.capital),
            "costs": asdict(request.costs),
            "instrument": asdict(instrument),
            "start": int(candles.open_time[first]),
            "end": int(candles.open_time[-1]) + candles.step_ms,
            "seed": request.seed,
        }
        digest = hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()
        return {
            "run_id": digest[:12],
            **inputs,
            "result": summarize(result),
            "benchmark": summarize(benchmark),
            "comparison": compare(result, benchmark, request.seed),
        }
