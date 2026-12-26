"""Cas d'usage du labo : synchroniser, tester, comparer, ouvrir le coffre."""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from . import ENGINE_VERSION
from .data import quality, sources
from .data.store import CandleStore
from .engine import Costs, run_backtest
from .errors import DataError, RefusedError, UsageError
from .journal import Journal
from .metrics import VERDICTS, compare, summarize
from .model import DAY_MS, Candles, Instrument
from .strategies import BuyAndHold, resolve

VAULT_DAYS = 365
OUTCOMES = ("supported", "refuted", "inconclusive")
MAX_TEXT = 2000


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
        return self.journal.conclude(hypothesis_id, outcome, explanation)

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
        return {**result, "trials": self.journal.trial_count()}

    def open_vault(self, request: Request) -> dict:
        """Juge une seule stratégie, une seule fois, sur la période gardée secrète."""
        vault = self._vault()
        if vault["opened_at"] is not None:
            raise RefusedError(
                "Le coffre a déjà été ouvert. Son résultat reste lisible avec : trader vault status"
            )
        candles, instrument = self.store.load(request.symbol, request.interval)
        result = self._evaluate(request, candles, instrument, vault["start"])
        self.journal.open_vault(result)
        return {**result, "trials": self.journal.trial_count()}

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
