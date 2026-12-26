"""État d'un marché et ce qui a suivi, dans le passé, des états semblables."""

from __future__ import annotations

import math

import numpy as np

from .errors import DataError
from .metrics import YEAR_DAYS
from .model import DAY_MS, Candles

FAST_DAYS, SLOW_DAYS, VOLATILITY_DAYS, FORWARD_DAYS = 50, 200, 30, 30
TRENDS = ("down", "mixed", "up")


def market_state(candles: Candles) -> dict:
    """Description à la dernière bougie reçue. Aucune prévision."""
    per_day = DAY_MS // candles.step_ms
    close = candles.close
    needed = SLOW_DAYS * per_day
    if len(close) <= needed:
        raise DataError(f"Il faut plus de {SLOW_DAYS} jours d'historique pour décrire ce marché")

    trend, slow = _trends(close, per_day)

    window = VOLATILITY_DAYS * per_day
    returns = np.diff(np.log(close), prepend=np.nan)
    squares = _rolling_mean(returns**2, window) - _rolling_mean(returns, window) ** 2
    volatility = np.sqrt(np.maximum(squares, 0) * per_day * 365)
    known = volatility[~np.isnan(volatility)]
    rank = float((known <= known[-1]).mean())

    peak = int(close.argmax())
    known_trend = trend[needed - 1 :]
    return {
        "as_of": int(candles.open_time[-1]) + candles.step_ms,
        "close": float(close[-1]),
        "trend": TRENDS[trend[-1] + 1],
        "distance_to_200d_average": float(close[-1] / slow[-1] - 1),
        "returns": {
            f"{days}d": _past_return(close, days * per_day) for days in (7, 30, 90, SLOW_DAYS, 365)
        },
        "volatility_30d": float(known[-1]),
        "volatility_rank": rank,
        "volatility_level": "low" if rank < 1 / 3 else "high" if rank > 2 / 3 else "normal",
        "drawdown_from_peak": float(close[-1] / close[peak] - 1),
        "days_since_peak": (len(close) - 1 - peak) / per_day,
        "what_followed": {
            "days": FORWARD_DAYS,
            "same_trend": _followed(close, trend == trend[-1], needed, per_day),
            "any_time": _followed(close, np.ones(len(close), bool), needed, per_day),
        },
        "time_in_same_trend": float((known_trend == trend[-1]).mean()),
    }


def current_state(candles: Candles, vault_start: int) -> dict:
    """État grossier de la dernière bougie, sans prix ni rendement du coffre (ADR 0009)."""
    state = market_state(candles)
    per_day = DAY_MS // candles.step_ms
    past = candles.before(vault_start).close
    trend, _ = _trends(past, per_day)
    same = trend == TRENDS.index(state["trend"]) - 1
    band = min(int(-state["drawdown_from_peak"] * 10), 9)
    return {
        "as_of": state["as_of"],
        "trend": state["trend"],
        "volatility_level": state["volatility_level"],
        "drawdown_from_peak_between": [-(band + 1) / 10, -band / 10],
        "what_followed_before_vault": {
            "days": FORWARD_DAYS,
            "same_trend": _followed(past, same, SLOW_DAYS * per_day, per_day),
        },
    }


def lived_years(candles: Candles) -> dict | None:
    """Toutes les périodes d'un an réellement vécues en gardant le marché, hors frais."""
    times, close = candles.open_time, candles.close
    ends = np.searchsorted(times, times + YEAR_DAYS * DAY_MS)
    starts = np.flatnonzero(ends < len(times))
    if len(starts) == 0:
        return None
    ends = ends[starts]
    returns = close[ends] / close[starts] - 1

    def year(position: int) -> dict:
        return {
            "return": float(returns[position]),
            "start": int(times[starts[position]]),
            "end": int(times[ends[position]]),
        }

    return {
        "worst": year(int(returns.argmin())),
        "best": year(int(returns.argmax())),
        "median_return": float(np.median(returns)),
        "share_of_loss": float((returns < 0).mean()),
        "start": int(times[0]),
        "end": int(times[-1]),
    }


def _trends(close: np.ndarray, per_day: int) -> tuple[np.ndarray, np.ndarray]:
    slow = _rolling_mean(close, SLOW_DAYS * per_day)
    fast = _rolling_mean(close, FAST_DAYS * per_day)
    # 1 : prix et moyenne courte au-dessus de la longue ; -1 : les deux en dessous.
    trend = np.where((close > slow) & (fast > slow), 1, 0)
    return np.where((close < slow) & (fast < slow), -1, trend), slow


def _rolling_mean(values: np.ndarray, window: int) -> np.ndarray:
    result = np.full(len(values), np.nan)
    first = int(np.isnan(values[0]))
    total = np.concatenate(([0.0], np.cumsum(values[first:])))
    if len(total) > window:
        result[first + window - 1 :] = (total[window:] - total[:-window]) / window
    return result


def _past_return(close: np.ndarray, bars: int) -> float | None:
    return float(close[-1] / close[-1 - bars] - 1) if len(close) > bars else None


def _followed(close: np.ndarray, state: np.ndarray, first: int, per_day: int) -> dict | None:
    """Rendements des 30 jours suivants ; `episodes` compte les séries, pas les bougies."""
    bars = FORWARD_DAYS * per_day
    index = np.arange(first - 1, len(close) - bars)
    index = index[state[index]]
    if len(index) == 0:
        return None
    ahead = close[index + bars] / close[index] - 1
    p10, p50, p90 = (float(value) for value in np.percentile(ahead, (10, 50, 90)))
    episodes = 1 + int((np.diff(index) > 1).sum())
    independent = math.ceil(len(index) / bars)
    return {
        "p10": p10,
        "p50": p50,
        "p90": p90,
        "share_positive": float((ahead > 0).mean()),
        "episodes": episodes,
        "independent_months": independent,
    }
