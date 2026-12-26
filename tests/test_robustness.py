from dataclasses import dataclass, replace

import numpy as np
import pytest
from helpers import BINANCE_LIKE, candles_from, random_walk
from test_data import FakeExchange
from test_metrics import curve

from agent_trader import strategies
from agent_trader.engine import Costs, run_backtest
from agent_trader.errors import DataError, RefusedError, UsageError
from agent_trader.lab import Lab, Request
from agent_trader.metrics import compare
from agent_trader.robustness import luck_check, neighbours, one_year_risk, worst_drops
from agent_trader.strategies import BuyAndHold, Param, StrategySpec, resolve

TEXT = "Une phrase assez longue."


def noise(rng, drift=0.0, days=1500):
    return curve(100 * np.exp(np.cumsum(rng.normal(drift, 0.03, days))))


def lucky(result, reference, trials):
    return luck_check(compare(result, reference, 1), trials)["passes"]


def test_the_best_of_100_random_witnesses_is_not_declared_good():
    candles = random_walk(1200, seed=9)
    setup = (BINANCE_LIKE, Costs(), 1000)
    reference = run_backtest(candles, BuyAndHold(), *setup)
    checks = []
    for seed in range(100):
        strategy, _ = resolve("random", {"seed": seed})
        comparison = compare(run_backtest(candles, strategy, *setup), reference, 1)
        checks.append((luck_check(comparison, 100)["p_value"], comparison))
    best = min(checks, key=lambda item: item[0])[1]
    assert luck_check(best, 1)["passes"]
    assert not luck_check(best, 100)["passes"]


def test_correction_keeps_false_discoveries_rare():
    """100 marchés, 20 stratégies sans avantage : la meilleure ne passe qu'une fois sur dix."""
    flat = curve(np.full(1500, 100.0))
    rng = np.random.Generator(np.random.PCG64(5))
    raw = corrected = 0
    for _ in range(100):
        best = max((noise(rng) for _ in range(20)), key=lambda run: run.equity[-1])
        raw += lucky(best, flat, 1)
        corrected += lucky(best, flat, 20)
    assert raw > 60
    assert corrected < 20


def test_correction_is_exact_even_for_tiny_probabilities():
    assert luck_check({"p_value": 0.01}, 2)["adjusted_p_value"] == pytest.approx(0.0199)
    assert luck_check({"p_value": 1e-20}, 100)["adjusted_p_value"] == pytest.approx(1e-18)
    assert luck_check({"p_value": 1.0}, 5)["adjusted_p_value"] == 1


def test_a_strong_advantage_survives_the_correction():
    flat = curve(np.full(1500, 100.0))
    rng = np.random.Generator(np.random.PCG64(6))
    assert sum(lucky(noise(rng, drift=0.005), flat, 100) for _ in range(20)) >= 18


def test_p_value_agrees_with_the_bootstrap():
    rng = np.random.Generator(np.random.PCG64(7))
    flat = curve(np.full(1500, 100.0))
    for _ in range(10):
        comparison = compare(noise(rng, drift=0.0005), flat, 1)
        assert comparison["p_value"] == pytest.approx(
            1 - comparison["share_above_benchmark"], abs=0.03
        )


@dataclass(frozen=True)
class Cycle:
    """Stratégie piège : ne marche qu'avec la période exacte du marché fabriqué."""

    period: int

    def decide(self, view):
        invested = len(view.close) % self.period < self.period // 2
        if invested == (view.exposure > 0):
            return None
        return float(invested)


@pytest.fixture
def cycling(tmp_path, monkeypatch):
    spec = StrategySpec("cycle", "Piège", Cycle, (Param("period", 20, 2, 100),))
    monkeypatch.setitem(strategies.STRATEGIES, "cycle", spec)
    rng = np.random.Generator(np.random.PCG64(8))
    wave = np.where(np.arange(2000) % 20 < 10, 0.01, -0.01) + rng.normal(0, 0.005, 2000)
    closes = 20_000 * np.exp(np.cumsum(wave))
    opens = np.concatenate(([20_000], closes[:-1]))
    lab = Lab(tmp_path, FakeExchange(candles_from(opens, closes)))
    lab.sync("BTCUSDT", "1d")
    return lab


def test_a_strategy_tuned_on_one_point_is_flagged(cycling):
    run = cycling.backtest(Request("BTCUSDT", "cycle", {"period": 20}, capital=1000))
    assert run["comparison"]["verdict"] == "above"
    assert run["luck_check"]["passes"]
    report = cycling.robustness(run["run_id"])
    codes = [item["code"] for item in report["warnings"]]
    assert codes == ["fragile_parameters"]
    assert report["neighbours"]["count"] == 2
    assert report["costs"][1]["advantage_p50"] < report["costs"][0]["advantage_p50"]
    assert cycling.journal.trial_count() == 1


@pytest.fixture
def lab(tmp_path):
    lab = Lab(tmp_path, FakeExchange(random_walk(1500, seed=4)))
    lab.sync("BTCUSDT", "1d")
    return lab


def test_report_matches_its_run_and_is_reproducible(lab):
    run = lab.backtest(Request("BTCUSDT", "sma_cross", {"fast": 5, "slow": 20}, capital=1000))
    report = lab.robustness(run["run_id"])
    assert report == lab.robustness(run["run_id"])
    assert report["advantage_p50"] == run["comparison"]["annual_advantage"]["p50"]
    assert report["luck_check"] == run["luck_check"]
    for side, key in (("result", "strategy_return"), ("benchmark", "benchmark_return")):
        growth = np.prod([1 + period[key] for period in report["periods"]])
        assert growth - 1 == pytest.approx(run[side]["total_return"])
    assert report["worst_market_drops"][0]["benchmark_return"] <= -0.2


def test_changed_data_or_engine_are_refused(lab, monkeypatch):
    run = lab.backtest(Request("BTCUSDT", "cash", {}))
    monkeypatch.setattr("agent_trader.lab.ENGINE_VERSION", "9.9.9")
    with pytest.raises(UsageError, match="relancez"):
        lab.robustness(run["run_id"])
    monkeypatch.undo()
    candles, instrument = lab.store.load("BTCUSDT", "1d")
    lab.store.save(replace(candles, volume=candles.volume * 2), instrument)
    with pytest.raises(DataError, match="ont changé"):
        lab.robustness(run["run_id"])


def test_short_run_has_no_verdict(lab):
    start = lab.journal.vault()["start"] - 100 * 86_400_000
    run = lab.backtest(Request("BTCUSDT", "cash", {}, start=start))
    assert run["luck_check"] is None
    report = lab.robustness(run["run_id"])
    assert report["one_year_risk"]["strategy"] is None
    assert report["warnings"] == []


def test_supported_needs_more_than_luck(cycling, monkeypatch):
    idea = cycling.propose(TEXT, "above", 0.5, TEXT, TEXT)["hypothesis_id"]
    cycling.backtest(Request("BTCUSDT", "cycle", {"period": 20}, capital=1000), idea)
    monkeypatch.setattr("agent_trader.robustness.LUCK_LIMIT", -1)
    with pytest.raises(RefusedError, match="hasard"):
        cycling.conclude(idea, "supported", TEXT)
    monkeypatch.undo()
    assert cycling.conclude(idea, "supported", TEXT)["concluded_at"]


def test_neighbours_stay_valid():
    around = neighbours("sma_cross", {"fast": 20, "slow": 22})
    assert around == [{"fast": 16, "slow": 22}, {"fast": 20, "slow": 26}]
    assert neighbours("cash", {}) == []


def test_worst_drops_do_not_overlap():
    benchmark = curve([100, 50, 100, 80, 120, 60, 90])
    drops = worst_drops(curve([100] * 7), benchmark)
    assert [round(row["benchmark_return"], 2) for row in drops] == [-0.5, -0.5, -0.2]
    spans = sorted((row["start"], row["end"]) for row in drops)
    assert all(left[1] <= right[0] for left, right in zip(spans, spans[1:], strict=False))
    assert worst_drops(curve([100] * 3), curve([100, 110, 120])) == []


def test_smaller_exposure_means_smaller_risk():
    rng = np.random.Generator(np.random.PCG64(3))
    rows = one_year_risk(noise(rng), 1)
    drops = [row["probability_of_20pct_drop"] for row in rows]
    assert [row["exposure"] for row in rows] == [1.0, 0.5, 0.25]
    assert drops[0] > drops[1] > drops[2]
