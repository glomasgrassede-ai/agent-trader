import json

import numpy as np
import pytest
from helpers import random_walk
from test_data import FakeExchange

from agent_trader.errors import DataError, RefusedError, UsageError
from agent_trader.lab import Lab, Request
from agent_trader.model import DAY_MS
from agent_trader.report import SECTIONS, render


@pytest.fixture
def lab(tmp_path):
    lab = Lab(tmp_path, FakeExchange(random_walk(2000, seed=4)))
    lab.sync("BTCUSDT", "1d")
    return lab


def generator(seed=1):
    return np.random.Generator(np.random.PCG64(seed))


def test_only_the_movements_remain(lab):
    name = lab.create_blind("1d", generator())
    assert name == "BLIND01"
    hidden, _ = lab.store.load(name, "1d")
    source = lab.reveal_blind(name)
    real, _ = lab.store.load("BTCUSDT", "1d")
    first = int(np.searchsorted(real.open_time, source["start"]))
    part = real.slice(first, first + len(hidden))
    assert np.diff(np.log(hidden.close)) == pytest.approx(np.diff(np.log(part.close)))
    assert hidden.open[0] == pytest.approx(100)
    assert hidden.open_time[-1] < 1_262_304_000_000  # avant 2010 : aucune date réelle
    assert (part.open_time[0] - hidden.open_time[0]) % (7 * DAY_MS) == 0


def test_hidden_windows_never_enter_the_vault(lab):
    vault = lab.journal.vault()["start"]
    for seed in range(20):
        assert lab.reveal_blind(lab.create_blind("1d", generator(seed)))["end"] <= vault


def test_nothing_shown_to_the_agent_names_the_source(lab):
    name = lab.create_blind("1d", generator())
    run = lab.backtest(Request(name, "buy_hold", {}))
    seen = json.dumps([lab.describe(name, "1d"), run, lab.robustness(run["run_id"])])
    assert "BTC" not in seen
    state = lab.analyze(name, "1d")
    assert (state["symbol"], state["today"]) == (name, None)
    texts = dict.fromkeys(SECTIONS, f"Sur {name}, la pire baisse est de {{r1.max_drawdown}}.")
    question = "Que penser de ce marché ?"
    saved = lab.write_report(question, "do_nothing", 0.5, [run["run_id"]], texts)
    assert "BTC" not in render(saved)
    assert "état actuel caché" in render(saved)


def test_refusals(lab):
    lab.create_blind("1d", generator())
    with pytest.raises(RefusedError):
        lab.sync("BLIND01", "1d")
    for name in ("BLIND02", "BTCUSDT", "BLIND"):
        with pytest.raises(UsageError):
            lab.reveal_blind(name)
    with pytest.raises(DataError):
        lab.create_blind("1h")


def test_too_little_history(tmp_path):
    lab = Lab(tmp_path, FakeExchange(random_walk(1000)))
    lab.sync("BTCUSDT", "1d")
    with pytest.raises(DataError, match="2 ans"):
        lab.create_blind("1d")
