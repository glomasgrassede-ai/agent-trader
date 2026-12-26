import numpy as np
import pytest
from helpers import FREE, START, candles_from, random_walk

from agent_trader.engine import Backtest, Costs, run_backtest
from agent_trader.metrics import compare, daily_log_returns, summarize
from agent_trader.model import DAY_MS
from agent_trader.strategies import BuyAndHold, Cash

NO_COST = Costs(0, 0, 0)


def curve(equity, capital=100.0, step=DAY_MS) -> Backtest:
    equity = np.asarray(equity, float)
    times = START + np.arange(len(equity)) * step
    return Backtest(capital, times, equity, np.zeros(len(equity)), (), 0)


def test_summary_of_a_known_curve():
    summary = summarize(curve([110, 88, 121]))
    assert summary["total_return"] == pytest.approx(0.21)
    assert summary["max_drawdown"] == pytest.approx(-0.2)
    returns = np.array([0.1, -0.2, 0.375])
    assert summary["sharpe"] == pytest.approx(returns.mean() / returns.std(ddof=1) * 365**0.5)


def test_short_or_flat_curves_have_missing_metrics():
    summary = summarize(curve([100] * 100))
    assert summary["annual_return"] is None
    assert summary["sharpe"] is None
    assert summary["max_drawdown"] == 0


def test_annual_return_after_two_years():
    equity = 100 * np.exp(np.linspace(0, np.log(4), 731))[1:]
    assert summarize(curve(equity))["annual_return"] == pytest.approx(1.0)


def test_hourly_curve_is_reduced_to_utc_days():
    equity = 100 + np.arange(72)
    returns = daily_log_returns(curve(equity, step=3_600_000))
    assert returns == pytest.approx(np.diff(np.log([100, 123, 147, 171])))


def test_comparison_needs_enough_days():
    assert compare(curve([100] * 179), curve([100] * 179), 1) is None


def test_comparison_is_reproducible_and_ordered():
    a, b = (curve(100 * random_walk(500, seed=s).close / 20_000) for s in (1, 2))
    first = compare(a, b, 7)
    assert first == compare(a, b, 7)
    assert first != compare(a, b, 8)
    interval = first["annual_advantage"]
    assert interval["p10"] < interval["p50"] < interval["p90"]


def test_constant_advantage_is_recovered():
    days = np.arange(1, 401)
    strong, flat = curve(100 * 1.001**days), curve(np.full(400, 100.0))
    ahead = compare(strong, flat, 1)
    assert ahead["annual_advantage"]["p10"] == pytest.approx(1.001**365 - 1)
    assert ahead["verdict"] == "above"
    assert compare(flat, strong, 1)["verdict"] == "below"
    assert compare(flat, flat, 1)["verdict"] == "inconclusive"


def test_interval_coverage_without_real_advantage():
    """Sans avantage réel, « above » doit rester rare : environ 10 % des marchés."""
    verdicts = []
    for seed in range(200):
        rng = np.random.Generator(np.random.PCG64(seed))
        noise = 100 * np.exp(np.cumsum(rng.normal(0, 0.03, 1500)))
        verdicts.append(compare(curve(noise), curve(np.full(1500, 100.0)), 1)["verdict"])
    assert 0.04 < verdicts.count("above") / 200 < 0.20
    assert 0.04 < verdicts.count("below") / 200 < 0.20


def test_buy_and_hold_tracks_the_market():
    candles = candles_from(np.linspace(100, 200, 50), np.linspace(100, 200, 50))
    result = run_backtest(candles, BuyAndHold(), FREE, NO_COST, 1000)
    growth = candles.close[-1] / candles.open[1]
    assert summarize(result)["final_equity"] == pytest.approx(1000 * growth, rel=1e-6)
    idle = summarize(run_backtest(candles, Cash(), FREE, NO_COST, 1000))
    assert idle["total_return"] == 0
