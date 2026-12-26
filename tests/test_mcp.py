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
    assert len(catalog) <= 12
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
    assert call("get_run", run_id=run["run_id"])[1]["run_id"] == run["run_id"]
    assert [item["run_id"] for item in call("list_runs")[1]] == [run["run_id"]]
    failed, done = call(
        "conclude_hypothesis",
        hypothesis_id=idea["hypothesis_id"],
        outcome="inconclusive",
        explanation="Les données ne permettent pas de trancher.",
    )
    assert not failed
    assert done["concluded_at"]
    assert call("list_hypotheses")[1] == [done]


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
    assert call("list_runs")[1] == []
    assert call("get_run", run_id=result["run_id"])[0]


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
