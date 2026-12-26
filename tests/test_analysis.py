import numpy as np
import pytest
from helpers import START, candles_from, random_walk

from agent_trader.analysis import market_state
from agent_trader.errors import DataError
from agent_trader.model import DAY_MS


def trending(daily, count=600, interval="1d"):
    closes = 100 * np.exp(daily * np.arange(count))
    return candles_from(closes, closes, interval)


def test_steady_rise_and_fall():
    up, down = market_state(trending(0.01)), market_state(trending(-0.01))
    assert (up["trend"], down["trend"]) == ("up", "down")
    assert up["returns"]["30d"] == pytest.approx(np.expm1(0.3))
    assert up["drawdown_from_peak"] == 0
    assert down["days_since_peak"] == 599
    assert up["volatility_30d"] == pytest.approx(0, abs=1e-6)
    followed = up["what_followed"]["same_trend"]
    assert followed["p10"] == pytest.approx(np.expm1(0.3))
    assert followed["episodes"] == 1
    assert up["as_of"] == START + 600 * DAY_MS


def test_volatility_is_annualised_for_each_interval():
    for interval, per_day in (("1d", 1), ("4h", 6)):
        noise = np.where(np.arange(260 * per_day) % 2, 0.01, -0.01)
        closes = 100 * np.exp(np.cumsum(noise))
        state = market_state(candles_from(closes, closes, interval))
        assert state["volatility_30d"] == pytest.approx(0.01 * (365 * per_day) ** 0.5, rel=0.01)


def test_short_history():
    with pytest.raises(DataError):
        market_state(random_walk(200))
    state = market_state(random_walk(201))
    assert state["returns"]["365d"] is None
    assert state["what_followed"]["same_trend"] is None


def test_what_followed_uses_only_the_past():
    candles = random_walk(900, seed=2)
    state = market_state(candles.slice(0, 600))
    assert state == market_state(candles.before(int(candles.open_time[600])))
