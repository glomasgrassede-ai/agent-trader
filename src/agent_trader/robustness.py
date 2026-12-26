"""Critique d'un run : ce résultat tient-il encore si l'on change un peu les conditions ?"""

from __future__ import annotations

import math
from collections.abc import Mapping

import numpy as np

from .engine import Backtest
from .errors import UsageError
from .metrics import BLOCK_DAYS, MIN_DAYS, daily_log_returns
from .strategies import STRATEGIES, resolve

PERIODS = 4
RISK_DAYS, RISK_DRAWS = 365, 2000
EXPOSURES = (1.0, 0.5, 0.25)
LUCK_LIMIT = 0.10

WARNINGS = {
    "no_advantage": "Pas d'avantage à vérifier : l'avance médiane est nulle ou négative.",
    "may_be_luck": "Vu le nombre d'essais, ce résultat peut venir du hasard.",
    "unstable_over_time": "En avance sur la moitié des périodes au plus.",
    "fragile_parameters": "Des réglages voisins perdent plus de la moitié de l'avance.",
    "cost_sensitive": "L'avance disparaît si les coûts doublent.",
}


def luck_check(comparison: Mapping | None, trials: int) -> dict | None:
    """Probabilité d'un résultat au moins aussi bon sans avantage réel, sur `trials` essais."""
    if comparison is None:
        return None
    single = comparison["p_value"]
    # Forme précise de 1 - (1 - p) ** n, qui vaudrait 0 pour un très petit p.
    adjusted = -math.expm1(max(trials, 1) * math.log1p(-single)) if single < 1 else 1.0
    return {
        "p_value": single,
        "trials": trials,
        "adjusted_p_value": adjusted,
        "limit": LUCK_LIMIT,
        "passes": adjusted <= LUCK_LIMIT,
    }


def neighbours(name: str, params: Mapping[str, float]) -> list[dict[str, float]]:
    """Chaque paramètre déplacé de 20 % vers le bas et vers le haut, un seul à la fois."""
    found = []
    for param in STRATEGIES[name].params:
        value = params[param.name]
        step = max(1, round(abs(value) * 0.2)) if param.integer else abs(value) * 0.2
        for moved in (value - step, value + step):
            candidate = {**params, param.name: min(max(moved, param.low), param.high)}
            try:
                _, candidate = resolve(name, candidate)
            except UsageError:
                continue
            if candidate != params and candidate not in found:
                found.append(candidate)
    return found


def by_period(result: Backtest, benchmark: Backtest) -> list[dict]:
    edges = np.linspace(0, len(result.equity), PERIODS + 1).astype(int)
    rows = []
    for start, stop in zip(edges[:-1], edges[1:], strict=True):
        if stop == start:
            continue
        values = [_growth(run, start, stop) for run in (result, benchmark)]
        rows.append(
            {
                "start": int(result.open_time[start]),
                "end": int(result.open_time[stop - 1]),
                "strategy_return": values[0],
                "benchmark_return": values[1],
            }
        )
    return rows


def _growth(run: Backtest, start: int, stop: int) -> float:
    before = run.equity[start - 1] if start else run.capital
    return float(run.equity[stop - 1] / before - 1)


def worst_drops(result: Backtest, benchmark: Backtest, count: int = 3) -> list[dict]:
    """Les plus fortes baisses de la référence, sans recouvrement, et la stratégie en face."""
    segments = [(0, len(benchmark.equity))]
    drops = []
    while segments and len(drops) < count:
        found = [(*_deepest(benchmark.equity, *segment), segment) for segment in segments]
        depth, peak, trough, segment = min(found)
        if depth >= 0:
            break
        segments.remove(segment)
        segments += [
            part for part in ((segment[0], peak), (trough, segment[1])) if part[0] < part[1]
        ]
        drops.append(
            {
                "start": int(benchmark.open_time[peak]),
                "end": int(benchmark.open_time[trough]),
                "benchmark_return": depth,
                "strategy_return": float(result.equity[trough] / result.equity[peak] - 1),
            }
        )
    return drops


def _deepest(equity: np.ndarray, start: int, stop: int) -> tuple[float, int, int]:
    part = equity[start:stop]
    trough = int((part / np.maximum.accumulate(part)).argmin())
    peak = int(part[: trough + 1].argmax())
    return float(part[trough] / part[peak] - 1), start + peak, start + trough


def one_year_risk(result: Backtest, seed: int) -> list[dict] | None:
    """Un an simulé par blocs de 30 jours tirés du passé, selon la part du capital engagée."""
    returns = np.expm1(daily_log_returns(result))
    days = len(returns)
    if days < MIN_DAYS:
        return None
    rng = np.random.Generator(np.random.PCG64(seed))
    blocks = -(-RISK_DAYS // BLOCK_DAYS)
    starts = rng.integers(0, days, size=(RISK_DRAWS, blocks, 1))
    index = (starts + np.arange(BLOCK_DAYS)).reshape(RISK_DRAWS, -1)[:, :RISK_DAYS] % days
    drawn = returns[index]
    rows = []
    for exposure in EXPOSURES:
        wealth = np.cumprod(1 + exposure * drawn, axis=1)
        wealth = np.concatenate((np.ones((RISK_DRAWS, 1)), wealth), axis=1)
        deepest = (wealth / np.maximum.accumulate(wealth, axis=1) - 1).min(axis=1)
        p10, p50, p90 = (float(value) for value in np.percentile(wealth[:, -1] - 1, (10, 50, 90)))
        rows.append(
            {
                "exposure": exposure,
                "return": {"p10": p10, "p50": p50, "p90": p90},
                "probability_of_loss": float((wealth[:, -1] < 1).mean()),
                "probability_of_20pct_drop": float((deepest <= -0.2).mean()),
                "probability_of_50pct_drop": float((deepest <= -0.5).mean()),
            }
        )
    return rows


def warnings(
    comparison: Mapping | None,
    luck: Mapping | None,
    periods: list[dict],
    around: list[float],
    double_cost: float | None,
) -> list[str]:
    """Codes de `WARNINGS`, dans un ordre fixe."""
    if comparison is None:
        return []
    middle = comparison["annual_advantage"]["p50"]
    if middle <= 0:
        return ["no_advantage"]
    ahead = sum(row["strategy_return"] > row["benchmark_return"] for row in periods)
    checks = {
        "may_be_luck": not luck["passes"],
        "unstable_over_time": ahead <= len(periods) / 2,
        "fragile_parameters": bool(around) and float(np.median(around)) < middle / 2,
        "cost_sensitive": double_cost is not None and double_cost <= 0,
    }
    return [code for code, raised in checks.items() if raised]
