from __future__ import annotations

import numpy as np

from agent_trader.model import INTERVAL_MS, Candles, Instrument

START = 1_600_000_000_000 // 86_400_000 * 86_400_000
FREE = Instrument("BTCUSDT", 1e-8, 0.0)
BINANCE_LIKE = Instrument("BTCUSDT", 1e-5, 5.0)


def candles_from(opens, closes, interval="1d") -> Candles:
    opens, closes = np.asarray(opens, float), np.asarray(closes, float)
    times = START + np.arange(len(opens)) * INTERVAL_MS[interval]
    high, low = np.maximum(opens, closes), np.minimum(opens, closes)
    return Candles("BTCUSDT", interval, times, opens, high, low, closes, np.ones(len(opens)))


def random_walk(count: int, seed: int = 0, interval="1d", drift=0.0) -> Candles:
    rng = np.random.Generator(np.random.PCG64(seed))
    closes = 20_000 * np.exp(np.cumsum(rng.normal(drift, 0.03, count)))
    opens = np.concatenate(([20_000], closes[:-1])) * np.exp(rng.normal(0, 0.002, count))
    return candles_from(opens, closes, interval)


class Script:
    """Stratégie de test : une cible fixée à l'avance pour chaque clôture."""

    def __init__(self, *targets):
        self.targets = targets
        self.seen = []

    def decide(self, view):
        self.seen.append(len(view.close))
        index = len(view.close) - 1
        return self.targets[index] if index < len(self.targets) else None
