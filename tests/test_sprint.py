import asyncio
import json
import os

import pytest
from mcp import Client

from agent_trader import cli, sprint
from agent_trader.errors import DataError, RefusedError, UsageError
from agent_trader.journal import Journal
from agent_trader.mcp_server import build_sprint
from agent_trader.sprint import Sprint, create

WHY = "Le prix rebondit depuis trois minutes."


class LiveExchange:
    """Binance en direct, en mémoire : le prix suit une liste, une valeur par minute."""

    def __init__(self, prices):
        self.prices, self.now, self.down = prices, 0.0, False

    def clock(self):
        return 1_800_000_000 + self.now

    def sleep(self, seconds):
        self.now += seconds

    def price(self, minute):
        return self.prices[min(max(minute, 0), len(self.prices) - 1)]

    def __call__(self, url, params):
        if self.down:
            raise DataError("coupure")
        minute = int(self.now // 60)
        if url.endswith("/bookTicker"):
            price = self.price(minute)
            return {"bidPrice": str(price), "askPrice": str(price + 1)}
        if url.endswith("/exchangeInfo"):
            filters = [
                {"filterType": "LOT_SIZE", "stepSize": "0.00001000"},
                {"filterType": "NOTIONAL", "minNotional": "5.00000000"},
            ]
            return {"symbols": [{"filters": filters}]}
        assert params["interval"] == "1m"
        start = 1_800_000_000_000
        rows = []
        for at in range(minute - params["limit"] + 1, minute + 1):
            first, last = self.price(at), self.price(at + 1)
            high, low = max(first, last), min(first, last)
            rows.append([start + at * 60_000, *map(str, (first, high, low, last, 1))])
        return rows


@pytest.fixture
def journal(tmp_path, monkeypatch):
    monkeypatch.setattr(sprint.shutil, "which", lambda name: f"/bin/{name}")
    return Journal(tmp_path / "journal.sqlite")


def begin(journal, prices, goal=0.01, minutes=10):
    market = LiveExchange(prices)
    item = create(journal, 1000, goal, minutes, "haiku", 0.5)
    return market, Sprint(journal, item["sprint_id"], market, market.clock, market.sleep, 0)


def test_a_round_trip_is_exact(journal):
    market, play = begin(journal, [50_000, 51_000, 51_000])
    play.market()
    bought = play.buy(WHY)
    lots = int(1000 / (50_001 * 1.0002 * 1.001) / 1e-5)
    paid = lots * 1e-5 * 50_001 * 1.0002
    assert bought["position"] == "invested"
    market.sleep(60)
    sold = play.sell(WHY)
    received = lots * 1e-5 * 51_000 * 0.9998
    expected = 1000 - paid * 1.001 + received * 0.999
    assert sold["value_if_sold_now"] == pytest.approx(expected, abs=1e-4)
    result = play.finish()["result"]
    assert result["final"] == pytest.approx(expected)
    assert result["reached"]
    assert result["orders"] == 2
    assert result["fees"] == pytest.approx((paid + received) * 0.001)
    assert result["hold"] == pytest.approx(expected, rel=1e-4)


def test_time_runs_out_and_the_rest_is_sold(journal):
    market, play = begin(journal, [50_000] * 20, minutes=5)
    play.buy(WHY)
    seen = play.wait(180, "J'attends un mouvement.")
    assert (seen["finished"], seen["minutes_left"]) == (False, 2.0)
    seen = play.wait(180, "J'attends encore.")
    assert seen["finished"]
    assert market.now == 300
    assert "non passé" in play.sell(WHY)["note"]
    result = play.finish()["result"]
    assert result["orders"] == 2
    assert not result["reached"]
    assert 996 < result["final"] < 998
    assert result["random_count"] == 100
    assert play.finish()["result"] == result


def test_doing_nothing_costs_nothing(journal):
    market, play = begin(journal, [50_000 - 100 * minute for minute in range(20)])
    play.wait(120, "Le prix baisse, je reste dehors.")
    result = play.finish()["result"]
    assert (result["final"], result["orders"], result["fees"]) == (1000, 0, 0)
    assert result["hold"] < 1000


def test_ties_with_random_players_are_not_wins(journal):
    market, play = begin(journal, [50_000] * 20)
    play.wait(120, "Rien ne bouge, je reste dehors.")
    result = play.finish()["result"]
    assert result["random_ahead"] == 0
    assert result["random_beaten"] < result["random_count"]


def test_random_players_also_pay_to_sell(journal):
    # +0,15 % ne couvre pas un aller-retour : personne ne peut finir gagnant.
    market, play = begin(journal, [50_000] * 9 + [50_075] * 5)
    for _ in range(3):
        play.wait(180, "Rien ne bouge, je reste dehors.")
    result = play.finish()["result"]
    assert result["random_beaten"] > 0
    assert result["random_ahead"] == 0


def test_one_tool_at_a_time(journal):
    market, play = begin(journal, [50_000] * 20)
    refused = []

    def sleep(seconds):
        with pytest.raises(RefusedError, match="Un seul outil"):
            play.buy(WHY)
        refused.append(seconds)

    play.sleep = sleep
    play.wait(60, "J'attends un mouvement.")
    assert refused == [60]
    assert play.buy(WHY)["position"] == "invested"


def test_chained_tools_are_refused(journal):
    market, play = begin(journal, [50_000] * 20)
    play.thinking = 60
    play.wait(60, "J'attends un mouvement.")
    for _ in range(2):
        with pytest.raises(RefusedError, match="Lis d'abord"):
            play.wait(60, "J'attends encore.")
    assert market.now == 60
    play.thinking = 0
    play.wait(60, "J'ai lu, j'attends encore.")
    assert market.now == 120


def test_state_survives_a_restart(journal):
    market, play = begin(journal, [50_000, 50_500, 51_000])
    play.buy(WHY)
    again = Sprint(journal, play.sprint["sprint_id"], market, market.clock, market.sleep, 0)
    assert again.market()["position"] == "invested"
    with pytest.raises(RefusedError, match="déjà investi"):
        again.buy(WHY)


def test_an_outage_never_loses_the_account(journal):
    market, play = begin(journal, [50_000] * 5)
    play.buy(WHY)
    market.down = True
    for action in (play.market, play.finish, lambda: play.sell(WHY)):
        with pytest.raises(DataError):
            action()
    assert journal.sprint(1)["ended_at"] is None
    market.down = False
    assert play.finish()["result"]["orders"] == 2


def test_stopping_sells_the_rest(journal):
    market, play = begin(journal, [50_000] * 5)
    play.buy(WHY)
    journal.stop_sprint(1)
    assert play.market()["finished"]
    assert play.finish()["result"]["orders"] == 2


def test_the_model_sees_an_index_and_five_tools(journal):
    market, play = begin(journal, [50_000] * 5)

    async def session():
        async with Client(build_sprint(play)) as client:
            tools = (await client.list_tools()).tools
            seen = await client.call_tool("market", {})
            refused = await client.call_tool("sell", {"reason": WHY})
            return {tool.name for tool in tools}, seen, refused

    names, seen, refused = asyncio.run(session())
    assert names == {"market", "buy", "sell", "wait", "review"}
    assert "50000" not in json.dumps(seen.structured_content)
    assert seen.structured_content["bid_index"] == pytest.approx(100, abs=0.01)
    assert refused.is_error
    assert "rien à vendre" in refused.content[0].text


@pytest.mark.parametrize(
    "bad",
    [
        (5, 0.01, 10, "haiku", 1),
        (10, 0, 10, "haiku", 1),
        (10, 0.01, 4, "haiku", 1),
        (10, 0.01, 10, "gpt", 1),
        (10, 0.01, 10, "haiku", 50),
        (float("nan"), 0.01, 10, "haiku", 1),
    ],
)
def test_limits(journal, bad):
    with pytest.raises(UsageError):
        create(journal, *bad)


def test_one_at_a_time_unless_abandoned(journal, monkeypatch):
    create(journal, 10, 0.01, 5, "haiku", 1)
    with pytest.raises(RefusedError):
        create(journal, 10, 0.01, 5, "haiku", 1)
    later = sprint.time.time() + 3600
    monkeypatch.setattr(sprint.time, "time", lambda: later)
    assert create(journal, 10, 0.01, 5, "haiku", 1)["sprint_id"] == 2
    assert journal.sprint(1)["result"] == {"error": "Interrompu"}


def fake_claude(folder, body):
    path = folder / "claude"
    path.write_text(f"#!/bin/sh\n{body}\n", "utf-8")
    path.chmod(0o755)


def test_the_launcher_gives_only_the_five_tools(tmp_path, monkeypatch, capsys):
    fake_claude(
        tmp_path, f'printf "%s\\n" "$@" > {tmp_path}/args; echo \'{{"total_cost_usd": 1}}\''
    )
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("AGENT_TRADER_HOME", str(tmp_path / "home"))
    order = ["sprint", "start", "--minutes", "5", "--model", "haiku", "--budget", "0.3"]
    assert cli.main(["--json", *order]) == 0
    ended = json.loads(capsys.readouterr().out)
    assert "jamais regardé" in ended["result"]["error"]
    assert ended["result"]["cost_usd"] == 1
    sent = (tmp_path / "args").read_text("utf-8")
    assert "10.10 $" in sent
    lines = sent.splitlines()
    tools = lines[lines.index("--allowedTools") + 1 : lines.index("--max-budget-usd")]
    assert tools == [f"mcp__defi__{name}" for name in sprint.TOOLS]
    assert lines[lines.index("--tools") + 1] == ""
    assert lines[lines.index("--max-budget-usd") + 1] == "0.3"
    assert "--strict-mcp-config" in lines


def test_a_stop_request_ends_the_model(tmp_path, monkeypatch):
    fake_claude(tmp_path, "exec sleep 60")
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    journal = Journal(tmp_path / "journal.sqlite")
    item = create(journal, 10, 0.01, 5, "haiku", 1)
    journal.stop_sprint(item["sprint_id"])
    started = sprint.time.monotonic()
    assert sprint.run(journal, tmp_path, item["sprint_id"], poll_seconds=0.05)["ended_at"]
    assert sprint.time.monotonic() - started < 10
