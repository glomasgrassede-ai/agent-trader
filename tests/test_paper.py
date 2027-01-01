import json
from dataclasses import replace

import numpy as np
import pytest
from helpers import FREE, candles_from, random_walk
from test_data import FakeExchange

from agent_trader import cli
from agent_trader.engine import Costs, run_backtest
from agent_trader.errors import DataError, RefusedError, UsageError
from agent_trader.lab import Lab, Request
from agent_trader.model import DAY_MS
from agent_trader.paper import Script, calibration, next_open, replay

REASON = "Le marché reste sous sa moyenne longue."
MARKET = random_walk(1000, seed=4)


@pytest.fixture
def lab(tmp_path, monkeypatch):
    lab = Lab(tmp_path, FakeExchange(MARKET.slice(0, 700)))
    monkeypatch.setattr("agent_trader.lab.time.time", lambda: lab.fetch.now / 1000)
    return lab


def advance(lab, days, sync=True):
    """Fait passer le temps ; la dernière bougie de la source est toujours en cours."""
    count = len(lab.fetch.candles) + days
    lab.fetch.candles = MARKET.slice(0, count)
    lab.fetch.now += days * DAY_MS
    if sync:
        lab.sync("BTCUSDT", "1d")


def decide(lab, target, probability=0.5):
    """Comme l'agent : relit la prévision échue quand il y en a une."""
    due = lab.paper_status()["to_review"]
    review = {"reasoning": "cannot_tell", "text": REASON} if due else None
    return lab.decide_paper(target, probability, REASON, review=review)


def test_a_decision_never_uses_a_price_already_known(lab):
    account = lab.start_paper("BTCUSDT", 1000)
    today = int(MARKET.open_time[699])
    assert today < lab.fetch.now < account["start"] == today + DAY_MS
    saved = lab.decide_paper(1, 0.6, REASON)
    assert saved["execute_at"] == today + DAY_MS
    advance(lab, 3)
    (order,) = lab.paper_status()["orders"]
    assert order["time"] == saved["execute_at"]
    assert next_open(today) == today + DAY_MS


def test_the_account_equals_an_ordinary_backtest(lab):
    """Mêmes ordres que le moteur, avec des décisions calculées à la main puis rejouées."""
    lab.start_paper("BTCUSDT", 1000)
    targets = [1, None, 0.5, 0, None, 1]
    for target in targets:
        decide(lab, target)
        advance(lab, 2)
    status = lab.paper_status()
    assert status["days"] == 12 - 1

    class Direct:
        def decide(self, view):
            step = len(view.close) - 700
            return targets[step // 2] if 0 <= step < 12 and step % 2 == 0 else None

    candles, instrument = lab.store.load("BTCUSDT", "1d")
    direct = run_backtest(candles, Direct(), instrument, Costs(), 1000, 700)
    assert status["agent"]["final_equity"] == float(direct.equity[-1])
    assert [order["time"] for order in status["orders"]] == [trade.time for trade in direct.trades]
    assert len(status["orders"]) == 4


def test_past_state_never_changes(lab):
    lab.start_paper("BTCUSDT", 1000)
    lab.decide_paper(1, 0.5, REASON)
    advance(lab, 10)
    before = lab.paper_status()
    decide(lab, 0, 0.2)
    advance(lab, 10)
    after = lab.paper_status()
    assert after["orders"][: len(before["orders"])] == before["orders"]
    assert after["price_index"][:9] == before["price_index"]


def test_resumes_after_days_offline(lab):
    lab.start_paper("BTCUSDT", 1000)
    lab.decide_paper(1, 0.5, REASON)
    advance(lab, 9, sync=False)
    with pytest.raises(DataError, match="synchronisez"):
        lab.decide_paper(0, 0.5, REASON)
    again = Lab(lab.home, lab.fetch)
    again.sync("BTCUSDT", "1d")
    assert again.paper_status()["days"] == 8
    decide(again, 0)
    assert len(again.paper_status()["decisions"]) == 2


def test_decisions_are_final(lab):
    with pytest.raises(RefusedError):
        lab.decide_paper(1, 0.5, REASON)
    lab.start_paper("BTCUSDT", 10)
    first = lab.decide_paper(1, 0.5, REASON)
    with pytest.raises(RefusedError, match="définitive"):
        lab.decide_paper(0, 0.5, REASON)
    assert lab.journal.paper_decisions(1) == [first]
    for bad in ((1.5, 0.5, REASON), (1, 70, REASON), (1, 0.5, "")):
        with pytest.raises(UsageError):
            lab.decide_paper(*bad)


def test_one_account_at_a_time(lab):
    lab.start_paper("BTCUSDT", 10)
    with pytest.raises(RefusedError, match="déjà actif"):
        lab.start_paper("BTCUSDT", 10)
    advance(lab, 5)
    stopped = lab.stop_paper()
    advance(lab, 5)
    later = lab.paper_status()
    assert (later["days"], later["agent"]) == (stopped["days"], stopped["agent"])
    with pytest.raises(RefusedError):
        lab.decide_paper(1, 0.5, REASON)
    lab.start_paper("BTCUSDT", 10)
    assert lab.paper_status()["accounts_so_far"] == 2
    for symbol, capital in (("BLIND01", 10), ("BTCUSDT", 0), ("BTCUSDT", float("nan"))):
        with pytest.raises(UsageError):
            lab.start_paper(symbol, capital)


def test_status_never_shows_a_real_price(lab):
    """Un prix ou une quantité dirait ce que le marché a fait dans le coffre."""
    lab.start_paper("BTCUSDT", 1000)
    lab.decide_paper(1, 0.5, REASON)
    advance(lab, 10)
    status = lab.paper_status()
    scaled = Lab(lab.home, lab.fetch)
    columns = {name: getattr(MARKET, name) * 2 for name in ("open", "high", "low", "close")}
    real, instrument = lab.store.load("BTCUSDT", "1d")
    double = replace(real, **{name: values[: len(real)] for name, values in columns.items()})
    scaled.store.save(double, replace(instrument, lot_step=instrument.lot_step / 2))
    with scaled.journal._open() as db:
        text = db.execute("SELECT content FROM paper_accounts").fetchone()[0]
        content = json.loads(text)
        content["instrument"]["lot_step"] /= 2
        db.execute("UPDATE paper_accounts SET content = ?", (json.dumps(content),))
    # Deux fois plus cher, même mouvement : rien de visible ne doit changer.
    other = scaled.paper_status()
    for key in ("agent", "buy_hold", "orders", "price_index", "random"):
        assert json.dumps(other[key]) == json.dumps(status[key])


def test_forecasts_wait_seven_days(lab):
    lab.start_paper("BTCUSDT", 1000)
    saved = lab.decide_paper(None, 0.8, REASON)
    advance(lab, 7)
    assert lab.paper_status()["decisions"][0]["was_up"] is None
    advance(lab, 1)
    status = lab.paper_status()
    first = int(np.searchsorted(MARKET.open_time, saved["execute_at"]))
    expected = bool(MARKET.close[first + 6] > MARKET.open[first])
    assert status["decisions"][0]["was_up"] is expected
    assert status["forecasts"]["brier"] == pytest.approx((0.8 - expected) ** 2)
    assert not status["forecasts"]["enough"]


def test_calibration_groups():
    pairs = [(0.7, True)] * 7 + [(0.7, False)] * 3 + [(1.0, True)] * 10
    result = calibration(pairs)
    assert result["enough"]
    assert [(row["count"], row["observed"]) for row in result["bins"]] == [(10, 0.7), (10, 1.0)]
    assert result["brier"] == pytest.approx(0.105)
    assert calibration([])["brier"] is None


def test_witnesses_and_reference():
    closes = 100 * 1.01 ** np.arange(80)
    candles = candles_from(closes, closes)
    account = {
        "start": int(candles.open_time[10]),
        "capital": 1000,
        "costs": vars(Costs(0, 0, 0)),
        "instrument": vars(FREE),
        "seed": 1,
    }
    decision = {"execute_at": account["start"], "exposure": 1.0, "probability_up": 1.0}
    state = replay(account, [decision], candles)
    assert state["agent"]["final_equity"] == state["buy_hold"]["final_equity"]
    assert state["random"]["beaten_by_agent"] == 100
    assert state["comparison"] is None


def test_a_decision_inside_a_gap_runs_at_the_next_open():
    candles = candles_from([100.0] * 10, [100.0] * 10)
    times = np.delete(candles.open_time, [4, 5])
    keep = {name: np.delete(getattr(candles, name), [4, 5]) for name in ("open", "high", "low")}
    keep |= {name: np.delete(getattr(candles, name), [4, 5]) for name in ("close", "volume")}
    holed = replace(candles, open_time=times, **keep)
    script = Script({int(candles.open_time[5]): 1.0})
    result = run_backtest(holed, script, FREE, Costs(), 1000)
    assert len(result.trades) == 1
    assert result.trades[0].time > candles.open_time[5]


def test_the_vault_stops_after_one_year(lab):
    lab.start_paper("BTCUSDT", 10)
    advance(lab, 40)
    vault = lab.journal.vault()["start"]
    assert lab.open_vault(Request("BTCUSDT", "cash", {}))["end"] == vault + 365 * DAY_MS


def test_a_due_forecast_must_be_reviewed_once(lab):
    lab.start_paper("BTCUSDT", 1000)
    review = {"reasoning": "good", "text": REASON}
    with pytest.raises(UsageError, match="Aucune prévision"):
        lab.decide_paper(1, 0.5, REASON, review=review)
    first = lab.decide_paper(1, 0.5, REASON)
    advance(lab, 7)
    assert lab.paper_status()["to_review"] is None
    advance(lab, 1)
    assert lab.paper_status()["to_review"] == first["execute_at"]
    for bad in (None, {**review, "reasoning": "lucky"}, {**review, "text": ""}):
        with pytest.raises(UsageError):
            lab.decide_paper(None, 0.5, REASON, review=bad)
    saved = lab.decide_paper(None, 0.5, REASON, review=review)
    assert saved["review"] == {**review, "of": first["execute_at"]}
    assert lab.paper_status()["to_review"] is None


def test_the_learner_has_its_own_account_and_reviews(lab):
    first = lab.start_paper("BTCUSDT", 1000)
    second = lab.start_paper("BTCUSDT", 1000, "learner")
    assert (first["owner"], second["owner"]) == ("agent", "learner")
    lab.decide_paper(1, 0.5, REASON)
    saved = lab.decide_paper(None, 0.5, REASON, "learner")
    assert lab.paper_status()["decisions"][0]["exposure"] == 1
    assert lab.paper_status("learner")["decisions"][0]["exposure"] is None
    advance(lab, 8)
    assert lab.paper_status("learner")["to_review"] == saved["execute_at"]
    assert lab.paper_status()["to_review"] == saved["execute_at"]
    review = {"reasoning": "good", "text": REASON}
    with pytest.raises(UsageError, match="to_review"):
        lab.decide_paper(None, 0.5, REASON, "learner")
    learner = lab.decide_paper(None, 0.5, REASON, "learner", review=review)
    assert learner["review"] == {**review, "of": saved["execute_at"]}
    with pytest.raises(UsageError):
        lab.decide_paper(None, 0.5, REASON, "inconnu")


def test_the_user_is_never_forced_to_review(lab):
    lab.start_paper("BTCUSDT", 1000, "user")
    lab.decide_paper(1, 0.5, REASON, "user")
    advance(lab, 9)
    lab.decide_paper(0, 0.5, REASON, "user")


def test_paper_in_the_terminal(lab, monkeypatch, capsys):
    monkeypatch.setattr(cli, "Lab", lambda: lab)
    monkeypatch.setattr(cli.sys.stdout, "isatty", lambda: True, raising=False)
    assert cli.main(["paper", "status"]) == DataError.exit_code
    assert cli.main(["paper", "start", "btcusdt"]) == 0
    assert "10 $ sur BTCUSDT" in capsys.readouterr().out
    lab.decide_paper(1, 0.8, REASON)
    assert cli.main(["paper", "status"]) == 0
    assert "à venir" in capsys.readouterr().out
    advance(lab, 12)
    assert cli.main(["paper", "status"]) == 0
    output = capsys.readouterr().out
    assert "témoins au hasard sur 100" in output
    assert "Trop court pour conclure" in output
    assert cli.main(["paper", "stop"]) == 0
    assert "arrêté" in capsys.readouterr().out
