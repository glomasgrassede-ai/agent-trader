"""Mesure le moteur sur des bougies synthétiques. Usage : uv run python scripts/bench.py"""

import platform
import resource
import statistics
import time

import numpy as np

from agent_trader import ENGINE_VERSION
from agent_trader.engine import Costs, run_backtest
from agent_trader.metrics import compare
from agent_trader.model import INTERVAL_MS, Candles, Instrument
from agent_trader.strategies import BuyAndHold, resolve

REPEATS = 5


def market(count: int, interval: str) -> Candles:
    rng = np.random.Generator(np.random.PCG64(42))
    close = 20_000 * np.exp(np.cumsum(rng.normal(0, 0.005, count)))
    open_ = np.concatenate(([20_000], close[:-1]))
    times = np.arange(count) * INTERVAL_MS[interval]
    high, low = np.maximum(open_, close), np.minimum(open_, close)
    return Candles("BTCUSDT", interval, times, open_, high, low, close, np.ones(count))


def measure(label: str, action) -> None:
    durations = []
    for _ in range(REPEATS):
        start = time.perf_counter()
        action()
        durations.append((time.perf_counter() - start) * 1000)
    middle, low, high = statistics.median(durations), min(durations), max(durations)
    print(f"| {label} | {middle:.0f} ms | {low:.0f} ms | {high:.0f} ms |")


def main() -> None:
    instrument, costs = Instrument("BTCUSDT", 1e-5, 5.0), Costs()
    print(f"Moteur {ENGINE_VERSION}, Python {platform.python_version()}, NumPy {np.__version__}\n")
    print("| Mesure | Médiane | Min | Max |\n|---|---|---|---|")
    for count, interval in ((3_400, "1d"), (82_000, "1h")):
        candles = market(count, interval)
        for name in ("sma_cross", "breakout"):
            strategy, _ = resolve(name, {})
            measure(
                f"`{name}`, {count} bougies {interval}",
                lambda s=strategy, c=candles: run_backtest(c, s, instrument, costs, 1000),
            )
    result = run_backtest(candles, strategy, instrument, costs, 1000)
    benchmark = run_backtest(candles, BuyAndHold(), instrument, costs, 1000)
    measure("Comparaison, 5 000 tirages", lambda: compare(result, benchmark, 42))
    print(
        f"\nMémoire maximale : {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:.0f} Mo"
    )


if __name__ == "__main__":
    main()
