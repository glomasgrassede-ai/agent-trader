import io
import json
from dataclasses import replace

import pytest
from helpers import random_walk
from test_data import FakeExchange

from agent_trader import cli
from agent_trader.errors import DataError, RefusedError, UsageError
from agent_trader.lab import Lab, Request
from agent_trader.model import DAY_MS

SMA = Request("BTCUSDT", "sma_cross", {"fast": 5, "slow": 20}, capital=1000)


@pytest.fixture
def market():
    return random_walk(1000, seed=4)


@pytest.fixture
def lab(tmp_path, market):
    lab = Lab(tmp_path, FakeExchange(market))
    lab.sync("BTCUSDT", "1d")
    return lab


def test_backtest_stops_before_the_vault(lab):
    vault = lab.journal.vault()
    end = lab.describe("BTCUSDT", "1d")["end"]
    assert vault["start"] == end - 365 * DAY_MS
    run = lab.backtest(SMA)
    assert run["end"] == vault["start"]


def test_backtest_into_the_vault_is_refused_and_not_recorded(lab):
    start = lab.journal.vault()["start"]
    with pytest.raises(RefusedError):
        lab.backtest(Request("BTCUSDT", "cash", {}, end=start + 1))
    assert lab.journal.runs() == []


def test_same_inputs_give_the_same_run_and_count_once(lab):
    first, second = lab.backtest(SMA), lab.backtest(SMA)
    assert first == second
    assert len(lab.journal.runs()) == 1
    other = lab.backtest(Request("BTCUSDT", "sma_cross", {"fast": 6, "slow": 20}, capital=1000))
    assert other["run_id"] != first["run_id"]
    assert other["trials"] == 2


def test_changing_only_the_capital_is_not_a_new_trial(lab):
    lab.backtest(SMA)
    run = lab.backtest(Request("BTCUSDT", "sma_cross", {"fast": 5, "slow": 20}, capital=10))
    assert run["trials"] == 1
    assert len(lab.journal.runs()) == 2


def test_new_data_moves_neither_the_vault_nor_past_runs(tmp_path, market):
    longer = random_walk(1100, seed=4)
    lab = Lab(tmp_path, FakeExchange(longer.slice(0, 1000)))
    lab.sync("BTCUSDT", "1d")
    before, run = lab.journal.vault(), lab.backtest(SMA)
    lab.fetch = FakeExchange(longer)
    assert lab.sync("BTCUSDT", "1d")["added"] == 100
    assert lab.journal.vault() == before
    assert lab.backtest(SMA) == run


def test_vault_opens_once(lab):
    result = lab.open_vault(SMA)
    vault = lab.journal.vault()
    assert result["start"] == vault["start"]
    assert vault["result"]["run_id"] == result["run_id"]
    for request in (SMA, Request("BTCUSDT", "cash", {})):
        with pytest.raises(RefusedError):
            lab.open_vault(request)
    with pytest.raises(RefusedError):
        lab.journal.open_vault({})
    assert lab.journal.vault() == vault


def test_failed_opening_keeps_the_vault_closed(lab):
    with pytest.raises(DataError):
        lab.open_vault(Request("ETHUSDT", "cash", {}))
    assert lab.journal.vault()["opened_at"] is None


def test_no_data_yet(tmp_path):
    with pytest.raises(DataError):
        Lab(tmp_path).backtest(SMA)


@pytest.fixture
def trader(lab, monkeypatch, capsys):
    monkeypatch.setenv("AGENT_TRADER_HOME", str(lab.home))

    def call(*argv):
        code = cli.main(list(argv))
        output = capsys.readouterr()
        return code, output.out, output.err

    return call


def test_cli_json_and_text(trader, monkeypatch):
    argv = (
        "backtest",
        "btcusdt",
        "--strategy",
        "sma_cross",
        "--set",
        "fast=5",
        "--capital",
        "1000",
    )
    code, out, _ = trader(*argv)
    payload = json.loads(out)
    assert code == 0
    assert payload["params"] == {"fast": 5, "slow": 100}
    monkeypatch.setattr(cli.sys.stdout, "isatty", lambda: True, raising=False)
    code, out, _ = trader(*argv)
    assert code == 0
    assert "Avance annuelle" in out
    assert payload["run_id"] in out
    assert "Hasard" in out
    assert json.loads(trader(*argv, "--json")[1]) == payload
    for command in (
        ("runs", "list"),
        ("runs", "show", payload["run_id"]),
        ("strategies",),
        ("robustness", payload["run_id"]),
    ):
        assert trader(*command)[0] == 0
    for command in (("vault", "status"), ("data", "show", "BTCUSDT")):
        assert trader(*command)[0] == 0


def test_cli_exit_codes(trader):
    assert trader("backtest", "BTCUSDT", "--strategy", "cash", "--set", "x")[0] == 2
    assert trader("backtest", "ETHUSDT", "--strategy", "cash")[0] == 3
    assert trader("backtest", "BTCUSDT", "--strategy", "cash", "--to", "2090-01-01")[0] == 4


class Keyboard(io.StringIO):
    def isatty(self):
        return True


def test_only_a_person_at_a_terminal_opens_the_vault(trader, lab, monkeypatch):
    command = ("vault", "open", "BTCUSDT", "--strategy", "cash")
    monkeypatch.setattr(cli.sys, "stdin", io.StringIO("OUVRIR\n"))
    assert trader(*command)[0] == 4
    monkeypatch.setattr(cli.sys, "stdin", Keyboard("oui\n"))
    assert trader(*command)[0] == 4
    assert lab.journal.vault()["opened_at"] is None
    monkeypatch.setattr(cli.sys, "stdin", Keyboard("OUVRIR\n"))
    assert trader(*command)[0] == 0
    monkeypatch.setattr(cli.sys, "stdin", Keyboard("OUVRIR\n"))
    code, _, err = trader(*command)
    assert code == 4
    assert "déjà été ouvert" in err


def propose(lab, expected="above"):
    text = "La tendance dure plusieurs semaines."
    return lab.propose(text, expected, 0.6, text, text)["hypothesis_id"]


def test_hypothesis_cycle(lab, trader):
    number = propose(lab, "inconclusive")
    run = lab.backtest(SMA, number)
    verdict = run["comparison"]["verdict"]
    expected = {"run_id": run["run_id"], "verdict": verdict, "known_before": False}
    assert lab.journal.hypothesis(number)["runs"] == [expected]
    lab.backtest(SMA, number)
    assert len(lab.journal.hypothesis(number)["runs"]) == 1
    done = lab.conclude(number, "inconclusive", "Rien de net sur ces données.")
    assert done["conclusion"]["outcome"] == "inconclusive"
    assert trader("hypotheses")[0] == 0
    with pytest.raises(RefusedError):
        lab.backtest(SMA, number)
    with pytest.raises(RefusedError):
        lab.conclude(number, "refuted", "Je change d'avis après coup.")


def test_conclusion_needs_evidence(lab):
    number = propose(lab, "above")
    with pytest.raises(RefusedError, match="Aucun test"):
        lab.conclude(number, "refuted", "Sans avoir rien testé.")
    run = lab.backtest(Request("BTCUSDT", "buy_hold", {}), number)
    assert run["comparison"]["verdict"] == "inconclusive"
    with pytest.raises(RefusedError, match="résultat attendu"):
        lab.conclude(number, "supported", "J'aimerais bien que ce soit vrai.")
    assert lab.conclude(number, "refuted", "Aucun avantage mesuré.")["concluded_at"]


def test_a_result_seen_before_does_not_confirm(lab, market):
    hold = Request("BTCUSDT", "buy_hold", {})
    lab.backtest(hold)
    number = propose(lab, "inconclusive")
    lab.backtest(hold, number)
    lab.backtest(replace(hold, capital=500), number)
    assert [run["known_before"] for run in lab.journal.hypothesis(number)["runs"]] == [True, True]
    with pytest.raises(RefusedError, match="déjà au journal"):
        lab.conclude(number, "supported", "Je le savais déjà.")
    lab.backtest(replace(hold, start=int(market.open_time[300])), number)
    assert lab.conclude(number, "supported", "Un nouveau run le montre.")["concluded_at"]


def test_choosing_another_period_is_a_new_trial(lab, market):
    lab.backtest(SMA)
    start = int(market.open_time[300])
    run = lab.backtest(replace(SMA, start=start))
    assert run["trials"] == 2


def test_invalid_hypotheses(lab):
    text = "Une phrase assez longue."
    for arguments in (
        (text, "up", 0.5, text, text),
        (text, "above", 1.5, text, text),
        (text, "above", float("nan"), text, text),
        ("court", "above", 0.5, text, text),
        (text, "above", 0.5, text, "x" * 2001),
    ):
        with pytest.raises(UsageError):
            lab.propose(*arguments)
    assert lab.journal.hypotheses() == []
    with pytest.raises(UsageError):
        lab.backtest(SMA, 99)
    assert lab.journal.runs() == []


def test_visible_candles_stop_at_the_vault(lab, market):
    start = lab.journal.vault()["start"]
    for end in (None, start + 100 * DAY_MS):
        visible = lab.visible_candles("BTCUSDT", "1d", end, 50)
        assert len(visible) == 50
        assert visible.open_time[-1] == start - DAY_MS
    assert len(lab.visible_candles("BTCUSDT", "1d", int(market.open_time[3]), 50)) == 3
