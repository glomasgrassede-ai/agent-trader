import pytest
from helpers import FREE, candles_from, random_walk

from agent_trader.engine import Costs, run_backtest
from agent_trader.errors import UsageError
from agent_trader.strategies import resolve


def trade_days(candles, name, params):
    strategy, _ = resolve(name, params)
    result = run_backtest(candles, strategy, FREE, Costs(0, 0, 0), 100)
    first = candles.open_time[0]
    return [(trade.side, (trade.time - first) // candles.step_ms) for trade in result.trades]


def test_buy_and_hold_buys_once():
    assert trade_days(random_walk(50), "buy_hold", {}) == [("buy", 1)]


def test_cash_never_trades():
    assert trade_days(random_walk(50), "cash", {}) == []


def test_sma_cross_follows_the_averages():
    closes = [10, 10, 10, 13, 13, 7, 7, 7]
    params = {"fast": 1, "slow": 3}
    assert trade_days(candles_from(closes, closes), "sma_cross", params) == [
        ("buy", 4),
        ("sell", 6),
    ]


def test_breakout_enters_and_exits():
    closes = [10, 10, 10, 12, 12, 9, 9]
    params = {"entry": 3, "exit": 2}
    assert trade_days(candles_from(closes, closes), "breakout", params) == [("buy", 4), ("sell", 6)]


def test_random_depends_only_on_its_seed():
    candles = random_walk(200)
    assert trade_days(candles, "random", {"seed": 1}) == trade_days(candles, "random", {"seed": 1})
    assert trade_days(candles, "random", {"seed": 1}) != trade_days(candles, "random", {"seed": 2})


@pytest.mark.parametrize(
    ("name", "params"),
    [
        ("inconnue", {}),
        ("cash", {"fast": 3}),
        ("sma_cross", {"fast": 2.5}),
        ("sma_cross", {"fast": 100, "slow": 20}),
        ("random", {"switch": 2}),
        ("random", {"switch": float("nan")}),
    ],
)
def test_invalid_configuration(name, params):
    with pytest.raises(UsageError):
        resolve(name, params)
