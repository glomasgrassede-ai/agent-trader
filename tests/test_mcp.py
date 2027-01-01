import asyncio
import os
import sys

import pytest
from helpers import random_walk
from mcp import Client, StdioServerParameters
from mcp.client.stdio import stdio_client
from test_data import FakeExchange

from agent_trader.lab import Lab, Request
from agent_trader.mcp_server import _day, build
from agent_trader.model import DAY_MS

TEXT = "La tendance dure plusieurs semaines."
IDEA = {
    "statement": TEXT,
    "expected": "inconclusive",
    "confidence": 0.6,
    "reasoning": TEXT,
    "refuted_if": TEXT,
}
TEST = {"symbol": "BTCUSDT", "strategy": "sma_cross", "params": {"fast": 5, "slow": 20}}


@pytest.fixture
def lab(tmp_path):
    lab = Lab(tmp_path, FakeExchange(random_walk(1000, seed=4)))
    lab.sync("BTCUSDT", "1d")
    return lab


@pytest.fixture
def call(lab):
    """Appelle un outil par le protocole ; renvoie (erreur, contenu)."""

    def run(name, **arguments):
        async def session():
            async with Client(build(lab), raise_exceptions=True) as client:
                result = await client.call_tool(name, arguments)
                if result.is_error:
                    return True, result.content[0].text
                content = result.structured_content
                return False, content["result"] if set(content) == {"result"} else content

        return asyncio.run(session())

    return run


def tools(lab):
    async def session():
        async with Client(build(lab)) as client:
            return (await client.list_tools()).tools

    return asyncio.run(session())


def test_catalog_is_short_and_cannot_open_the_vault(lab):
    catalog = tools(lab)
    assert len(catalog) == 12
    assert not [tool.name for tool in catalog if "vault" in tool.name]
    backtest = next(tool for tool in catalog if tool.name == "run_backtest")
    arguments = set(backtest.input_schema["properties"])
    assert "hypothesis_id" in backtest.input_schema["required"]
    assert not arguments & {"seed", "costs", "fee", "fee_rate", "slippage"}


def test_full_cycle(call, lab):
    assert call("lab_status")[1]["trials"] == 0
    _, idea = call("propose_hypothesis", **IDEA)
    failed, run = call("run_backtest", hypothesis_id=idea["hypothesis_id"], **TEST)
    assert not failed
    assert {"run_id", "seed", "engine_version", "trials"} <= set(run)
    assert set(run["comparison"]["annual_advantage"]) == {"p10", "p50", "p90"}
    assert call("read_journal", run_id=run["run_id"])[1]["run"]["result"] == run["result"]
    assert [item["run_id"] for item in call("read_journal")[1]["runs"]] == [run["run_id"]]
    failed, done = call(
        "conclude_hypothesis",
        hypothesis_id=idea["hypothesis_id"],
        outcome="inconclusive",
        explanation="Les données ne permettent pas de trancher.",
    )
    assert not failed
    assert done["concluded_at"]
    assert call("read_journal")[1]["hypotheses"] == [done]


def test_no_test_without_a_hypothesis(call, lab):
    assert call("run_backtest", **TEST)[0]
    failed, message = call("run_backtest", hypothesis_id=7, **TEST)
    assert failed
    assert "Hypothèse inconnue" in message
    assert lab.journal.trial_count() == 0


def test_vault_prices_never_leave(call, lab):
    start = lab.journal.vault()["start"]
    _, candles = call("get_candles", symbol="btcusdt", end="2090-01-01", limit=200)
    assert len(candles["rows"]) == 200
    assert candles["rows"][-1][0][:10] < _day(start)
    _, idea = call("propose_hypothesis", **IDEA)
    number = idea["hypothesis_id"]
    failed, message = call("run_backtest", hypothesis_id=number, end="2090-01-01", **TEST)
    assert failed
    assert "coffre" in message
    lab.open_vault(Request("BTCUSDT", "cash", {}))
    result = lab.journal.vault()["result"]
    assert call("lab_status")[1]["vault"] == {"starts": _day(start), "opened_by_user": True}
    assert call("read_journal")[1]["runs"] == []
    assert call("read_journal", run_id=result["run_id"])[0]


def test_report_and_today(call, lab, monkeypatch):
    end = lab.describe("BTCUSDT", "1d")["end"] / 1000
    monkeypatch.setattr("agent_trader.lab.time.time", lambda: end)
    today = call("analyze_market", symbol="BTCUSDT")[1]["today"]
    assert today["as_of"] == _day(int(end * 1000))
    assert not {"close", "returns", "days_since_peak"} & set(today)
    _, idea = call("propose_hypothesis", **IDEA)
    _, run = call("run_backtest", hypothesis_id=idea["hypothesis_id"], **TEST)
    names = ("answer", "reasons", "against", "unknowns", "change_if")
    texts = dict.fromkeys(names, "Mauvaise année : {r1.year_p10}, {r1.hold_year_p10} sinon.")
    draft = {
        "question": "Que faire de mes 10 $ ?",
        "decision": "do_nothing",
        "confidence": 0.6,
        "run_ids": [run["run_id"]],
        **texts,
    }
    failed, saved = call("write_report", **draft)
    assert not failed
    assert "Mauvaise année : " in saved["text"]
    assert "{" not in saved["text"]
    failed, message = call("write_report", **{**draft, "answer": "Vous gagnerez 30 dollars."})
    assert failed
    assert "30" in message
    description = next(tool for tool in tools(lab) if tool.name == "write_report").description
    figures = lab.journal.report(1)["runs"][0]["figures"]
    for name in ("capital", "trades", "periods", "luck_probability", "year_drop_half_probability"):
        assert name in description
        assert name in figures


def test_paper_account(call, lab):
    assert "trader paper start" in call("paper_status")[1]
    lab.start_paper("BTCUSDT", 10)
    failed, saved = call("paper_decide", exposure=1, probability_up=0.5, reason=TEXT)
    assert not failed
    assert saved["execute_at"].endswith("T00:00Z")
    failed, status = call("paper_status")
    assert not failed
    assert status["agent"] is None
    assert status["decisions"][0]["execute_at"] == saved["execute_at"][:10]
    lab.fetch.candles = random_walk(1010, seed=4)
    lab.fetch.now += 5 * DAY_MS
    call("sync_data", symbol="BTCUSDT")
    failed, status = call("paper_status")
    assert not failed
    assert status["price_index"][0][1] == 100
    assert status["orders"][0]["side"] == "buy"
    names = {tool.name for tool in tools(lab)}
    assert not {name for name in names if "start" in name or "stop" in name}


def test_the_learner_server_uses_its_account_and_notebook(lab, monkeypatch):
    lab.start_paper("BTCUSDT", 10)
    lab.start_paper("BTCUSDT", 10, "learner")
    monkeypatch.setattr("agent_trader.mcp_server.confirmed", lambda journal: ["Une leçon."])

    async def session(owner):
        async with Client(build(lab, owner), raise_exceptions=True) as client:
            status = await client.call_tool("paper_status", {})
            saved = await client.call_tool(
                "paper_decide",
                {"exposure": None, "probability_up": 0.5, "reason": TEXT},
            )
            return status.structured_content, saved.structured_content

    learner_status, _ = asyncio.run(session("learner"))
    assert learner_status["lessons"] == ["Une leçon."]
    assert learner_status["account_id"] == 2
    assert len(lab.paper_status("learner")["decisions"]) == 1
    assert lab.paper_status()["decisions"] == []
    with pytest.raises(ValueError):
        build(lab, "user")


def test_every_call_is_logged(call, lab):
    call("lab_status")
    call("read_journal", run_id="absent")
    failed, ok = lab.journal.agent_calls(10)
    assert (ok["tool"], ok["arguments"], ok["error"]) == ("lab_status", "{}", None)
    assert failed["tool"] == "read_journal"
    assert "absent" in failed["arguments"]
    assert "Run inconnu" in failed["error"]


def test_errors_reach_the_agent(call):
    assert "data sync" in call("get_candles", symbol="ETHUSDT")[1]
    assert "Date invalide" in call("get_candles", symbol="BTCUSDT", end="hier")[1]
    assert call("get_candles", symbol="BTCUSDT", limit=5000)[0]
    assert call("propose_hypothesis", **{**IDEA, "expected": "moon"})[0]


def test_real_process_over_stdio(lab):
    async def session():
        parameters = StdioServerParameters(
            command=sys.executable,
            args=["-m", "agent_trader.cli", "mcp"],
            env={**os.environ, "AGENT_TRADER_HOME": str(lab.home)},
        )
        async with Client(stdio_client(parameters)) as client:
            return (await client.call_tool("lab_status", {})).structured_content

    status = asyncio.run(asyncio.wait_for(session(), 30))
    assert status["markets"][0]["symbol"] == "BTCUSDT"
