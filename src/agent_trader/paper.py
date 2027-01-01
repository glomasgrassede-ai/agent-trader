"""Compte fictif en direct : seules les décisions sont gardées, le moteur rejoue (ADR 0011)."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np

from .engine import Backtest, Costs, run_backtest
from .metrics import compare, summarize
from .model import DAY_MS, Candles, Instrument, MarketView
from .strategies import BuyAndHold, resolve

AGENTS = ("agent", "learner")  # comptes tenus par un agent ; `learner` reçoit le carnet
OWNERS = (*AGENTS, "user")
INTERVAL = "1d"
FORECAST_DAYS = 7
WITNESSES = 100
MIN_FORECASTS = 20
BINS = 5
SUMMARY = ("final_equity", "total_return", "max_drawdown", "trades", "rejected_orders", "fees")


def next_open(now_ms: int) -> int:
    """Première ouverture strictement après `now_ms`."""
    return (now_ms // DAY_MS + 1) * DAY_MS


@dataclass(frozen=True)
class Script:
    """Rejoue des décisions datées par leur ouverture d'exécution."""

    targets: Mapping[int, float | None]

    def decide(self, view: MarketView) -> float | None:
        # En cas de trou de cotation, la dernière décision du trou compte.
        opens = view.open_time
        after = int(opens[-2]) + DAY_MS if len(opens) > 1 else 0
        until = int(opens[-1]) + DAY_MS
        due = [time for time in self.targets if after < time <= until]
        return self.targets[max(due)] if due else None


def replay(account: Mapping, decisions: Sequence[Mapping], candles: Candles) -> dict:
    """État du compte à la dernière bougie de `candles`, face à ses références."""
    first = int(np.searchsorted(candles.open_time, account["start"]))
    outcomes = [_outcome(item, candles) for item in decisions]
    state = {
        "days": len(candles) - first,
        "decisions": outcomes,
        "to_review": to_review(decisions, candles),
        "forecasts": calibration(
            [
                (item["probability_up"], item["was_up"])
                for item in outcomes
                if item["was_up"] is not None
            ]
        ),
    }
    if first >= len(candles):
        return {**state, "agent": None, "buy_hold": None, "random": None, "comparison": None}

    instrument, costs = Instrument(**account["instrument"]), Costs(**account["costs"])

    def simulate(strategy) -> Backtest:
        return run_backtest(candles, strategy, instrument, costs, account["capital"], first)

    agent = simulate(Script({item["execute_at"]: item["exposure"] for item in decisions}))
    hold = simulate(BuyAndHold())
    witnesses = np.array(
        [simulate(resolve("random", {"seed": seed})[0]).equity for seed in range(WITNESSES)]
    )
    others = witnesses[:, -1]
    band = np.percentile(witnesses, (10, 50, 90), axis=0)
    base = 100 / candles.open[first]
    columns = (candles.open, candles.high, candles.low, candles.close)
    return {
        **state,
        "agent": {**_short(agent), "exposure": float(agent.exposure[-1])},
        "buy_hold": _short(hold),
        "random": {
            "count": WITNESSES,
            "beaten_by_agent": int((agent.equity[-1] > others).sum()),
            "median_equity": float(np.median(others)),
        },
        # Clôture, compte, « acheter et garder », puis P10, P50 et P90 des témoins.
        "curve": [
            [int(time) + DAY_MS, *(float(value) for value in row)]
            for time, *row in zip(agent.open_time, agent.equity, hold.equity, *band, strict=True)
        ],
        "comparison": compare(agent, hold, account["seed"]),
        # Ni prix ni quantité : ils donneraient le niveau du marché à la fin du coffre.
        "orders": [
            {
                "time": trade.time,
                "side": trade.side,
                "amount": trade.quantity * trade.price,
                "fee": trade.fee,
            }
            for trade in agent.trades
        ],
        "price_index": [
            [int(candles.open_time[row]), *(float(column[row] * base) for column in columns)]
            for row in range(first, len(candles))
        ],
    }


def _short(result: Backtest) -> dict:
    summary = summarize(result)
    return {key: summary[key] for key in SUMMARY}


def _outcome(decision: Mapping, candles: Candles) -> dict:
    """`was_up` : le prix a-t-il monté dans les 7 jours suivant l'exécution ? `None` si inconnu."""
    times = candles.open_time
    start, end = decision["execute_at"], decision["execute_at"] + (FORECAST_DAYS - 1) * DAY_MS
    index = np.searchsorted(times, (start, end))
    known = [
        position < len(times) and times[position] == wanted
        for position, wanted in zip(index, (start, end), strict=True)
    ]
    was_up = bool(candles.close[index[1]] > candles.open[index[0]]) if all(known) else None
    executed = bool(len(times) and times[-1] >= start)
    return {**decision, "executed": executed, "was_up": was_up}


def to_review(decisions: Sequence[Mapping], candles: Candles) -> int | None:
    """Dernière décision dont la prévision est échue, si aucun bilan ne la couvre encore."""
    known = [
        item["execute_at"] for item in decisions if _outcome(item, candles)["was_up"] is not None
    ]
    reviewed = [item["review"]["of"] for item in decisions if item.get("review")]
    return known[-1] if known and known[-1] not in reviewed else None


def calibration(pairs: Sequence[tuple[float, bool]]) -> dict:
    """Probabilités annoncées face aux faits. Score de Brier : 0 parfait, 0,25 pour pile ou face."""
    groups = [[] for _ in range(BINS)]
    for probability, happened in pairs:
        groups[min(math.floor(probability * BINS), BINS - 1)].append((probability, happened))
    return {
        "count": len(pairs),
        "enough": len(pairs) >= MIN_FORECASTS,
        "brier": float(np.mean([(p - happened) ** 2 for p, happened in pairs])) if pairs else None,
        "bins": [
            {
                "from": index / BINS,
                "to": (index + 1) / BINS,
                "count": len(group),
                "announced": float(np.mean([p for p, _ in group])),
                "observed": float(np.mean([happened for _, happened in group])),
            }
            for index, group in enumerate(groups)
            if group
        ],
    }
