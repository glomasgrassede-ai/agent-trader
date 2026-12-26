import numpy as np
import pytest
from helpers import BINANCE_LIKE, FREE, Script, candles_from, random_walk

from agent_trader.engine import Costs, run_backtest
from agent_trader.errors import DataError, LabError, UsageError
from agent_trader.model import Candles, Instrument
from agent_trader.strategies import STRATEGIES, resolve

NO_COST = Costs(0, 0, 0)
WHOLE = Instrument("BTCUSDT", 1.0, 0.0)


def test_hand_computed_round_trip():
    candles = candles_from([10, 20, 30, 40], [10, 25, 35, 40])
    costs = Costs(fee_rate=0.01, half_spread=0.03, slippage=0.02)
    result = run_backtest(candles, Script(1.0, 0.0), WHOLE, costs, 100)
    buy, sell = result.trades
    # Décision à la clôture 0, achat à l'ouverture 1 : 20 × 1,05 = 21, 4 unités, frais 0,84.
    assert (buy.quantity, buy.price, buy.fee) == pytest.approx((4, 21, 0.84))
    # Décision à la clôture 1, vente à l'ouverture 2 : 30 × 0,95 = 28,5, frais 1,14.
    assert (sell.quantity, sell.price, sell.fee) == pytest.approx((4, 28.5, 1.14))
    assert (buy.impact_cost, sell.impact_cost) == pytest.approx((4, 6))
    assert result.equity == pytest.approx([100, 15.16 + 4 * 25, 128.02, 128.02])


def test_partial_exposure_and_reduction():
    candles = candles_from([10] * 4, [10] * 4)
    result = run_backtest(candles, Script(0.8, 0.3), WHOLE, NO_COST, 100)
    assert [(trade.side, trade.quantity) for trade in result.trades] == [("buy", 8), ("sell", 5)]
    assert result.exposure == pytest.approx([0, 0.8, 0.3, 0.3])


def test_strategy_sees_only_closed_candles_and_never_the_last_decision():
    script = Script()
    run_backtest(random_walk(5), script, FREE, NO_COST, 100)
    assert script.seen == [1, 2, 3, 4]


def test_history_before_the_period_is_visible():
    script = Script()
    result = run_backtest(random_walk(10), script, FREE, NO_COST, 100, first=6)
    assert script.seen == [6, 7, 8, 9]
    assert len(result.equity) == 4


@pytest.mark.parametrize("name", STRATEGIES)
def test_future_prices_never_change_the_past(name):
    candles = random_walk(400, seed=3)
    cut = 250
    tampered = {
        column: np.concatenate([getattr(candles, column)[:cut], getattr(candles, column)[cut:] * 7])
        for column in ("open", "high", "low", "close", "volume")
    }
    changed = Candles("BTCUSDT", "1d", candles.open_time, **tampered)
    strategy, _ = resolve(name, {})
    runs = [
        run_backtest(item, strategy, BINANCE_LIKE, Costs(), 1000)
        for item in (candles, changed, candles.slice(0, cut))
    ]
    for other in runs[1:]:
        assert np.array_equal(runs[0].equity[:cut], other.equity[:cut])
        limit = candles.open_time[cut]
        past = [[t for t in run.trades if t.time < limit] for run in (runs[0], other)]
        assert past[0] == past[1]


@pytest.mark.parametrize("seed", range(8))
def test_accounting_identity(seed):
    """Capital final = capital initial + ventes - achats - frais + position restante."""
    candles = random_walk(300, seed=seed)
    strategy, _ = resolve("random", {"switch": 0.3, "seed": seed})
    result = run_backtest(candles, strategy, BINANCE_LIKE, Costs(), 1000)
    assert len(result.trades) > 20
    cash, held = 1000.0, 0.0
    for trade in result.trades:
        sign = 1 if trade.side == "buy" else -1
        cash -= sign * trade.quantity * trade.price + trade.fee
        held += sign * trade.quantity
        assert cash > -1e-9
        assert held > -1e-9
    assert result.equity[-1] == pytest.approx(cash + held * candles.close[-1])


def test_costs_only_reduce_the_result():
    candles = random_walk(300, seed=5)
    strategy, _ = resolve("random", {"switch": 0.3})
    free = run_backtest(candles, strategy, FREE, NO_COST, 1000)
    paid = run_backtest(candles, strategy, FREE, Costs(), 1000)
    assert paid.equity[-1] < free.equity[-1]


def test_orders_below_the_minimum_are_refused():
    candles = candles_from([100] * 4, [100] * 4)
    result = run_backtest(candles, Script(1.0, 1.0), BINANCE_LIKE, Costs(), 4.9)
    assert result.trades == ()
    assert result.rejected_orders == 2
    assert result.equity[-1] == 4.9


def test_position_below_the_minimum_cannot_be_sold():
    candles = candles_from([100, 100, 40, 40], [100, 40, 40, 40])
    result = run_backtest(candles, Script(1.0, 0.0), BINANCE_LIKE, Costs(), 10)
    assert [trade.side for trade in result.trades] == ["buy"]
    assert result.rejected_orders == 1


@pytest.mark.parametrize("target", [-0.1, 1.1, float("nan")])
def test_invalid_target_is_an_error(target):
    with pytest.raises(LabError):
        run_backtest(random_walk(5), Script(target), FREE, NO_COST, 100)


def test_invalid_inputs():
    with pytest.raises(UsageError):
        run_backtest(random_walk(5), Script(), FREE, NO_COST, 0)
    with pytest.raises(DataError):
        run_backtest(random_walk(5), Script(), FREE, NO_COST, 100, first=5)
    with pytest.raises(UsageError):
        Costs(fee_rate=-0.1)


def test_candles_are_read_only():
    with pytest.raises(ValueError):
        random_walk(5).close[0] = 1
