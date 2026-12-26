"""Mesures d'un backtest et comparaison avec incertitude (ADR 0004).

Une mesure impossible vaut `None` (« non disponible »), jamais 0.
"""

from __future__ import annotations

import math

import numpy as np

from .engine import Backtest
from .model import DAY_MS

YEAR_DAYS = 365
BLOCK_DAYS = 30
MIN_DAYS = 6 * BLOCK_DAYS
DRAWS = 5000
VERDICTS = ("above", "below", "inconclusive")


def daily_log_returns(result: Backtest) -> np.ndarray:
    """Rendements logarithmiques entre clôtures de journées UTC, capital initial compris."""
    days = result.open_time // DAY_MS
    last_of_day = np.append(days[1:] != days[:-1], True)
    return np.diff(np.log(np.concatenate(([result.capital], result.equity[last_of_day]))))


def summarize(result: Backtest) -> dict[str, float | int | None]:
    path = np.concatenate(([result.capital], result.equity))
    returns = daily_log_returns(result)
    years = len(returns) / YEAR_DAYS
    growth = path[-1] / path[0]
    deviation = float(returns.std(ddof=1)) if len(returns) > 1 else 0.0
    simple = np.expm1(returns)
    spread = float(simple.std(ddof=1)) if len(returns) > 1 else 0.0
    return {
        "final_equity": float(path[-1]),
        "total_return": float(growth - 1),
        "annual_return": float(growth ** (1 / years) - 1) if years >= 1 else None,
        "max_drawdown": float((path / np.maximum.accumulate(path) - 1).min()),
        "annual_volatility": deviation * math.sqrt(YEAR_DAYS) if len(returns) > 1 else None,
        "sharpe": float(simple.mean() / spread * math.sqrt(YEAR_DAYS)) if spread > 0 else None,
        "time_invested": float((result.exposure > 0).mean()),
        "trades": len(result.trades),
        "rejected_orders": result.rejected_orders,
        "fees": float(sum(trade.fee for trade in result.trades)),
        "spread_and_slippage": float(sum(trade.impact_cost for trade in result.trades)),
    }


def compare(result: Backtest, benchmark: Backtest, seed: int) -> dict[str, object] | None:
    """Avance annuelle sur la référence, par bootstrap circulaire de blocs appariés."""
    advantage = daily_log_returns(result) - daily_log_returns(benchmark)
    days = len(advantage)
    if days < MIN_DAYS:
        return None
    blocks = math.ceil(days / BLOCK_DAYS)
    cumulative = np.concatenate(([0.0], np.cumsum(np.tile(advantage, 2))))
    block_sums = cumulative[BLOCK_DAYS : BLOCK_DAYS + days] - cumulative[:days]
    rng = np.random.Generator(np.random.PCG64(seed))
    starts = rng.integers(0, days, size=(DRAWS, blocks))
    yearly = np.expm1(block_sums[starts].sum(axis=1) * YEAR_DAYS / (blocks * BLOCK_DAYS))
    p10, p50, p90 = (float(value) for value in np.percentile(yearly, (10, 50, 90)))
    if p10 > 0:
        verdict = "above"
    elif p90 < 0:
        verdict = "below"
    else:
        verdict = "inconclusive"
    return {
        "annual_advantage": {"p10": p10, "p50": p50, "p90": p90},
        "share_above_benchmark": float((yearly > 0).mean()),
        "verdict": verdict,
        "seed": seed,
        "draws": DRAWS,
        "block_days": BLOCK_DAYS,
    }
