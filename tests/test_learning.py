import json

import numpy as np
import pytest
from test_sprint import WHY, begin

from agent_trader import cli, learning, sprint
from agent_trader.errors import RefusedError, UsageError
from agent_trader.journal import Journal
from agent_trader.lab import Lab
from agent_trader.learning import ARM, assign, chance, measure, notebook

LESSON = "Un seul wait à la fois, puis regarder le marché."


@pytest.fixture
def journal(tmp_path, monkeypatch):
    monkeypatch.setattr(sprint.shutil, "which", lambda name: name)
    return Journal(tmp_path / "journal.sqlite")


def add_lesson(journal, text=LESSON, name="fees"):
    return journal.add_lesson({"text": text, "measure": name, "sprint_id": 0})


def play_one(journal, effect, final=100.0, stopped=False):
    """Un défi terminé, avec des frais qui dépendent des leçons reçues."""
    lessons = assign(journal)
    content = {"capital": 100.0, "minutes": 10, "goal": 0.01, "lessons": lessons}
    number = journal.add_sprint(content)["sprint_id"]
    journal.add_sprint_event(number, "start", {"time": 0.0})
    journal.add_sprint_event(number, "view", {"time": 600.0, "value": 100.0, "hold": 100.0})
    if stopped:
        journal.stop_sprint(number)
    fees = effect(lessons["given"])
    journal.end_sprint(number, {"final": final, "fees": fees, "reached": False, "orders": 0})
    return lessons


def test_measures_by_hand():
    item = {"capital": 100.0, "minutes": 10, "stop_requested": False}
    item["result"] = {"final": 99.0, "fees": 0.4, "reached": False}
    events = [
        {"kind": "start", "time": 0},
        {"kind": "view", "time": 60, "value": 110.0, "hold": 100.0},
        {"kind": "thought", "time": 70},
        {"kind": "view", "time": 360, "value": 88.0, "hold": 98.0},
    ]
    seen = measure(item, events)
    assert seen["blind_minutes"] == 5
    assert seen["fees"] == pytest.approx(0.004)
    assert seen["drawdown"] == pytest.approx(0.2)
    assert seen["advantage"] == pytest.approx(0.01)
    assert measure({**item, "minutes": 20}, events)["blind_minutes"] == 14
    assert measure({**item, "stop_requested": True}, events) is None
    assert measure({**item, "result": {"error": "x"}}, events) is None


def test_exact_chance_by_hand():
    assert chance([1, 2], [3, 4], -1) == pytest.approx(1 / 6)
    assert chance([1, 2], [3, 4], 1) == 1
    assert chance([5, 5], [5, 5], 1) == 1


def test_a_helpful_lesson_is_confirmed_after_twelve_sprints(journal):
    number = add_lesson(journal)
    for count in range(2 * ARM):
        (lesson,) = notebook(journal)
        assert lesson["status"] == "testing", count
        assert abs(lesson["given"] - lesson["withheld"]) <= 1
        play_one(journal, lambda given, high=0.5 + count / 100: 0.1 if number in given else high)
    (lesson,) = notebook(journal)
    assert (lesson["status"], lesson["given"], lesson["withheld"]) == ("confirmed", ARM, ARM)
    assert lesson["with_lesson"] < lesson["without_lesson"]
    assert lesson["chance"] == pytest.approx(1 / 924)
    # Jugée une fois : des défis contraires ensuite ne changent rien, et elle reste donnée.
    for _ in range(3):
        assert play_one(journal, lambda given: 5.0)["given"] == [number]
    assert notebook(journal) == [lesson]


def test_a_useless_lesson_is_rejected_and_never_given_again(journal):
    add_lesson(journal)
    for _ in range(2 * ARM):
        play_one(journal, lambda given: 0.3)
    assert notebook(journal)[0]["status"] == "rejected"
    assert assign(journal) == {"given": [], "withheld": [], "seed": 1}


def test_a_lesson_that_costs_money_is_rejected(journal):
    number = add_lesson(journal)
    for count in range(2 * ARM):
        helped = number in assign(journal)["given"]
        play_one(
            journal,
            lambda given: 0.1 if number in given else 0.5,
            final=90 - count / 10 if helped else 100 + count / 10,
        )
    (lesson,) = notebook(journal)
    assert (lesson["status"], lesson["harmful"]) == ("rejected", True)


def test_luck_alone_is_rarely_confirmed():
    rng = np.random.default_rng(7)
    odds = np.array([chance(*rng.normal(size=(2, ARM)), 1) for _ in range(2000)])
    assert 0.035 < np.mean(odds < learning.LEVEL) < 0.065
    assert np.mean(odds < learning.LEVEL / 3) < 0.025


def test_each_new_lesson_faces_a_harder_threshold(journal):
    for index in range(3):
        add_lesson(journal, f"{LESSON} Version {index}")
    levels = [lesson["threshold"] for lesson in notebook(journal)]
    assert levels == pytest.approx([0.05, 0.025, 0.05 / 3])


def test_only_confirmed_lessons_are_given_to_the_learner(journal):
    number = add_lesson(journal)
    assert learning.confirmed(journal) == []
    for count in range(2 * ARM):
        play_one(journal, lambda given, high=0.5 + count / 100: 0.1 if number in given else high)
    assert learning.confirmed(journal) == [LESSON]
    journal.refuse_lesson(number)
    assert learning.confirmed(journal) == []


def test_a_stopped_sprint_proves_nothing(journal):
    add_lesson(journal)
    play_one(journal, lambda given: 0.1, stopped=True)
    (lesson,) = notebook(journal)
    assert lesson["given"] + lesson["withheld"] == 0


def test_the_user_has_the_last_word(journal):
    number = add_lesson(journal)
    journal.refuse_lesson(number)
    assert notebook(journal)[0]["status"] == "refused"
    assert assign(journal)["given"] == assign(journal)["withheld"] == []
    for wrong in (number, 99):
        with pytest.raises(UsageError):
            journal.refuse_lesson(wrong)


def test_the_review_closes_the_sprint(journal):
    market, play = begin(journal, [50_000] * 20, minutes=5)
    play.buy(WHY)
    with pytest.raises(RefusedError, match="pas fini"):
        play.review("good", WHY, None, None)
    play.wait(180, WHY)
    seen = play.wait(180, WHY)
    assert seen["finished"]
    assert seen["known_lessons"] == []
    with pytest.raises(UsageError, match="measure"):
        play.review("good", WHY, LESSON, None)
    assert play.review("good", WHY, LESSON, "blind_minutes")["lesson_id"] == 1
    with pytest.raises(RefusedError, match="déjà"):
        play.review("good", WHY, None, None)
    ended = play.finish()
    assert ended["result"]["orders"] == 2
    (lesson,) = notebook(journal)
    assert lesson["sprint_id"] == ended["sprint_id"]
    assert lesson["given"] + lesson["withheld"] == 0  # le défi d'origine ne compte pas


def test_no_order_after_an_early_review(journal):
    market, play = begin(journal, [50_000, 52_000, 52_000])
    play.buy(WHY)
    market.sleep(60)
    play.sell(WHY)
    play.review("good", WHY, None, None)
    assert "non passé" in play.buy(WHY)["note"]
    assert play.finish()["result"]["orders"] == 2


def test_the_notebook_stays_short_and_without_duplicates(journal):
    for index in range(learning.MAX_TESTING):
        add_lesson(journal, f"{LESSON} Version {index}")
    with pytest.raises(RefusedError, match="à vérifier"):
        learning.check_lesson(journal, "Une autre leçon.", "fees")
    journal.refuse_lesson(1)
    with pytest.raises(RefusedError, match="déjà"):
        learning.check_lesson(journal, f"  {LESSON.upper()}  version 0", "fees")
    assert learning.check_lesson(journal, "Une autre\nleçon.", "fees")["text"] == "Une autre leçon."


def test_only_given_lessons_reach_the_prompt(journal):
    first, second = add_lesson(journal), add_lesson(journal, "Ne jamais acheter en fin de défi.")
    text = sprint._lessons(journal, {"lessons": {"given": [second], "withheld": [first]}})
    assert "fin de défi" in text
    assert LESSON not in text
    assert sprint._lessons(journal, {}) == ""


def test_lessons_in_the_terminal(tmp_path, monkeypatch, capsys):
    lab = Lab(tmp_path, None)
    monkeypatch.setattr(cli, "Lab", lambda: lab)
    add_lesson(lab.journal)
    assert cli.main(["--json", "lessons", "list"]) == 0
    assert json.loads(capsys.readouterr().out)[0]["status"] == "testing"
    monkeypatch.setattr(cli.sys.stdout, "isatty", lambda: True, raising=False)
    assert cli.main(["lessons", "refuse", "1"]) == 0
    assert cli.main(["lessons", "list"]) == 0
    assert "refusée par vous" in capsys.readouterr().out
