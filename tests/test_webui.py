import http.client
import json
import re
import threading

import pytest
from test_paper import MARKET, REASON, advance
from test_paper import lab as lab  # même laboratoire, même horloge

from agent_trader import cli, webui
from agent_trader.errors import RefusedError, UsageError
from agent_trader.lab import Lab
from agent_trader.model import DAY_MS


@pytest.fixture
def server(lab):
    lab.sync("BTCUSDT", "1d")
    server = webui.create_server(lab, 0)
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
    thread.start()
    yield server
    server.shutdown()
    server.server_close()
    thread.join()


@pytest.fixture
def ask(server):
    port = server.server_address[1]

    def run(method, path, body=None, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        sent = {"X-Lab-Token": server.token, **(headers or {})}
        connection.request(method, path, body and json.dumps(body), sent)
        response = connection.getresponse()
        content = response.read()
        connection.close()
        kind = response.headers["Content-Type"]
        return response.status, json.loads(content) if "json" in kind else content.decode()

    return run


def test_page_and_assets_are_local(ask, server):
    status, page = ask("GET", "/")
    assert status == 200
    assert server.token in page
    for path in re.findall(r'(?:src|href)="(/[^"]+)"', page):
        assert ask("GET", path)[0] == 200
    sources = page + "".join(ask("GET", path)[1] for path in webui.ASSETS)
    assert set(re.findall(r"https?://[^\s\"']+", sources)) == {"http://www.w3.org/2000/svg"}
    assert "innerHTML" not in sources
    assert ask("GET", "/../webui.py")[0] == 404
    assert server.server_address[0] == "127.0.0.1"


def test_other_sites_cannot_act(ask, lab):
    order = {"capital": 10}
    for headers in ({"X-Lab-Token": "faux"}, {"Host": "evil.example"}):
        assert ask("POST", "/api/start", order, headers)[0] == 403
        assert ask("GET", "/api/state", headers=headers)[0] == 403
    assert ask("GET", "/", headers={"Host": "evil.example"})[0] == 403
    assert lab.journal.paper_accounts("user") == []


def test_the_user_plays_on_their_own_account(ask, lab):
    lab.start_paper("BTCUSDT", 10)
    agent = lab.paper_status()
    assert ask("POST", "/api/start", {"capital": 1000})[0] == 200
    order = {"exposure": 1, "probability_up": 0.6, "reason": REASON}
    assert ask("POST", "/api/decide", order)[0] == 200
    status, payload = ask("POST", "/api/decide", order)
    assert status == 409
    assert "définitive" in payload["error"]
    assert lab.paper_status() == agent
    lab.decide_paper(0, 0.5, REASON)
    advance(lab, 9)
    state = ask("GET", "/api/state")[1]
    assert (len(state["user"]["orders"]), len(state["agent"]["orders"])) == (1, 0)
    curve = state["user"]["curve"]
    assert curve[-1][1] == state["user"]["agent"]["final_equity"]
    assert curve[-1][2] == state["user"]["buy_hold"]["final_equity"]
    assert curve[-1][4] == pytest.approx(state["user"]["random"]["median_equity"])
    assert curve[0][0] == state["user"]["start"] + DAY_MS
    assert ask("POST", "/api/stop", {})[0] == 200
    assert lab.paper_status("user")["stopped_at"]
    assert lab.paper_status()["stopped_at"] is None


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("start", {}),
        ("start", {"capital": "10"}),
        ("start", {"capital": -5}),
        ("decide", {"exposure": 1, "probability_up": 0.5, "reason": REASON}),
        ("decide", {"exposure": True, "probability_up": 0.5, "reason": REASON}),
        ("decide", {"exposure": 1, "probability_up": 0.5}),
        ("open_vault", {}),
    ],
)
def test_bad_actions_are_explained(ask, path, body):
    status, payload = ask("POST", f"/api/{path}", body)
    assert status == 409
    assert payload["error"]


def test_state_follows_the_journal(ask, lab):
    first = ask("GET", "/api/state")[1]
    assert (first["agent"], first["user"], first["reports"]) == (None, None, [])
    assert ask("GET", "/api/pulse")[1]["version"] == first["version"]
    lab.propose(REASON, "inconclusive", 0.5, REASON, REASON)
    assert ask("GET", "/api/pulse")[1]["version"] != first["version"]
    assert len(ask("GET", "/api/state")[1]["hypotheses"]) == 1


def test_the_learner_account_is_shown(ask, lab):
    assert ask("GET", "/api/state")[1]["learner"] is None
    lab.start_paper("BTCUSDT", 10, "learner")
    learner = ask("GET", "/api/state")[1]["learner"]
    assert learner["account_id"] == lab.paper_status("learner")["account_id"]


def test_sprints_from_the_page(ask, lab, monkeypatch):
    launched = []
    monkeypatch.setattr(webui.sprint, "launch", lambda home, number: launched.append(number))
    monkeypatch.setattr(webui.sprint.shutil, "which", lambda name: name)
    order = {"capital": 10, "goal": 0.01, "minutes": 5, "model": "haiku", "budget": 0.5}
    assert ask("POST", "/api/sprint_start", {**order, "budget": 100})[0] == 409
    assert ask("POST", "/api/sprint_start", order)[0] == 200
    assert ask("POST", "/api/sprint_start", order)[0] == 409
    assert launched == [1]
    before = ask("GET", "/api/pulse")[1]["sprint"]
    lab.journal.add_sprint_event(1, "view", {"time": 1, "value": 10, "state": {"base": 12345}})
    assert ask("GET", "/api/pulse")[1]["sprint"] != before
    (item,) = ask("GET", "/api/sprints")[1]["items"]
    assert item["events"] == [{"kind": "view", "time": 1, "value": 10}]
    assert ask("POST", "/api/sprint_stop", {"sprint_id": 1})[0] == 200
    assert lab.journal.sprint(1)["stop_requested"]


def test_the_user_refuses_a_lesson(ask, lab):
    lab.journal.add_lesson({"text": "Attendre moins longtemps.", "measure": "fees", "sprint_id": 1})
    before = ask("GET", "/api/pulse")[1]["sprint"]
    assert ask("GET", "/api/sprints")[1]["lessons"][0]["status"] == "testing"
    assert ask("POST", "/api/lesson_refuse", {"lesson_id": 1})[0] == 200
    assert ask("POST", "/api/lesson_refuse", {"lesson_id": 1})[0] == 409
    assert ask("GET", "/api/sprints")[1]["lessons"][0]["status"] == "refused"
    assert ask("GET", "/api/pulse")[1]["sprint"] != before


def test_market_history_stops_at_the_vault(ask, lab):
    market = ask("GET", "/api/state")[1]["market"]
    assert market["history"][-1][0] <= lab.vault_start()
    assert not {"close", "returns"} & set(market["today"])


def test_an_older_journal_still_opens(lab):
    """Un compte créé avant les comptes d'utilisateur appartient à l'agent."""
    lab.start_paper("BTCUSDT", 10)
    with lab.journal._open() as db:
        db.execute("UPDATE paper_accounts SET content = json_remove(content, '$.owner')")
        db.execute("DROP INDEX one_active_account_per_owner")
        db.execute(
            "CREATE UNIQUE INDEX one_active_account ON paper_accounts ((stopped_at IS NULL)) "
            "WHERE stopped_at IS NULL"
        )
    again = Lab(lab.home, lab.fetch)
    assert again.paper_status()["account_id"] == 1
    again.start_paper("BTCUSDT", 10, "user")
    with pytest.raises(RefusedError):
        again.start_paper("BTCUSDT", 10)
    with pytest.raises(UsageError):
        again.start_paper("BTCUSDT", 10, "voisin")


def test_port_already_used(server, lab, monkeypatch, capsys):
    monkeypatch.setattr(cli, "Lab", lambda: lab)
    port = str(server.server_address[1])
    assert cli.main(["ui", "--no-open", "--port", port]) == UsageError.exit_code
    assert "déjà pris" in capsys.readouterr().err
    assert len(MARKET) == 1000
