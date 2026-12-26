import numpy as np
import pytest
from helpers import candles_from, random_walk
from test_data import FakeExchange

from agent_trader import cli
from agent_trader.analysis import current_state, lived_years
from agent_trader.errors import DataError, RefusedError, UsageError
from agent_trader.lab import Lab, Request
from agent_trader.report import SECTIONS, fill, render

SMA = Request("BTCUSDT", "sma_cross", {"fast": 5, "slow": 20})
TEXTS = dict.fromkeys(SECTIONS, "La pire baisse a été de {r1.max_drawdown}.")
QUESTION = "Dois-je placer mes 10 $ maintenant ?"


@pytest.fixture
def lab(tmp_path, monkeypatch):
    market = random_walk(1000, seed=4)
    lab = Lab(tmp_path, FakeExchange(market))
    lab.sync("BTCUSDT", "1d")
    now = lab.describe("BTCUSDT", "1d")["end"] / 1000 + 3600
    monkeypatch.setattr("agent_trader.lab.time.time", lambda: now)
    return lab


def write(lab, *runs, decision="do_nothing", **texts):
    ids = [run["run_id"] for run in runs]
    return lab.write_report(QUESTION, decision, 0.7, ids, {**TEXTS, **texts})


def test_figures_come_from_the_engine(lab):
    run = lab.backtest(SMA)
    saved = write(lab, run, answer="Sur {r1.capital}, il resterait {r1.year_p10_equity}.")
    drop = f"{run['result']['max_drawdown'] * 100:+.1f} %".replace(".", ",").replace("-", "−")
    assert saved["texts"]["against"] == f"La pire baisse a été de {drop}."
    risk = lab.robustness(run["run_id"])["one_year_risk"]["strategy"][0]
    left = f"{10 * (1 + risk['return']['p10']):.2f} $".replace(".", ",")
    assert saved["texts"]["answer"] == f"Sur 10,00 $, il resterait {left}."
    text = render(saved)
    assert text.count(left) >= 2
    assert QUESTION in text
    assert all(f"## {title}" in text for title in SECTIONS.values())
    assert lab.journal.report(saved["report_id"]) == saved


@pytest.mark.parametrize(
    "text",
    [
        "Le marché a perdu 42 dollars.",
        "Le marché gagne +12,3 % par an.",
        "Une chance sur ² environ.",
        "Le risque est de vingt pour cent.",
        "Un gain de dix percent est probable.",
        "Le total est {r1.magic} environ.",
        "Accolade {r1.max_drawdown perdue ici.",
        "Imbriqué {{r1.max_drawdown}} ici.",
        "Couleur \x1b[31m dans le terminal.",
    ],
)
def test_a_typed_figure_refuses_the_report(lab, text):
    run = lab.backtest(SMA)
    with pytest.raises(RefusedError):
        write(lab, run, reasons=text)
    assert lab.journal.reports() == []


def test_allowed_words():
    text = "Sur BLIND01, P10 vaut {r1.a} et P90 reste loin."
    assert fill("answer", text, {"r1.a": "−3,0 %"}, "BLIND01").startswith(
        "Sur BLIND01, P10 vaut −3"
    )


def test_paper_trading_needs_more_than_luck(lab):
    run = lab.backtest(SMA)
    with pytest.raises(RefusedError, match="chance"):
        write(lab, run, decision="paper_trade")
    with pytest.raises(UsageError):
        write(lab, run, decision="buy")


def test_invalid_citations(lab):
    run, other = lab.backtest(SMA), lab.backtest(Request("BTCUSDT", "cash", {}, capital=50))
    short = lab.backtest(Request("BTCUSDT", "cash", {}, start=run["end"] - 100 * 86_400_000))
    for runs in ([], [run, run], [run, other]):
        with pytest.raises(UsageError):
            write(lab, *runs)
    with pytest.raises(RefusedError, match="trop court"):
        write(lab, short)
    with pytest.raises(UsageError, match="inconnu"):
        write(lab, {"run_id": "absent"})


def test_old_data_refuses_the_report(lab, monkeypatch):
    run = lab.backtest(SMA)
    later = lab.describe("BTCUSDT", "1d")["end"] / 1000 + 5 * 86_400
    monkeypatch.setattr("agent_trader.lab.time.time", lambda: later)
    assert lab.analyze("BTCUSDT", "1d")["today"]["stale"]
    with pytest.raises(DataError, match="synchronisez"):
        write(lab, run)


def test_worst_and_best_lived_years(lab):
    """Vérifié en parcourant chaque période d'un an, hors du coffre."""
    text = "Au pire {worst_lived_equity}, au mieux {best_lived_equity}."
    saved = write(lab, lab.backtest(SMA), answer=text)
    close = lab.visible_candles("BTCUSDT", "1d", None, 5000).close
    ends = [10 * close[day + 365] / close[day] for day in range(len(close) - 365)]
    low, high = (f"{value:.2f} $".replace(".", ",") for value in (min(ends), max(ends)))
    assert saved["texts"]["answer"] == f"Au pire {low}, au mieux {high}."
    shown = render(saved)
    assert f"**Pire année : {low}**" in shown
    assert shown.index("Pire année") < shown.index("Un an possible")
    assert saved["lived_years"]["end"] < lab.vault_start()


def test_lived_years_need_more_than_a_year():
    assert lived_years(random_walk(365)) is None
    assert lived_years(random_walk(366))["worst"] == lived_years(random_walk(366))["best"]


def test_a_report_from_an_older_version_still_shows(lab):
    saved = write(lab, lab.backtest(SMA))
    del saved["lived_years"], saved["capital"]
    assert "Pire année" not in render(saved)


def test_today_shows_no_price_from_the_vault(lab):
    today = lab.analyze("BTCUSDT", "1d")["today"]
    assert set(today) == {
        "as_of",
        "trend",
        "volatility_level",
        "drawdown_from_peak_between",
        "what_followed_before_vault",
        "age_days",
        "stale",
    }
    low, high = today["drawdown_from_peak_between"]
    assert high - low == pytest.approx(0.1)
    assert round(low * 10) == pytest.approx(low * 10)
    assert lab.analyze("BTCUSDT", "1d", end=lab.vault_start())["today"] is None


def test_paper_trading_is_allowed_when_the_advantage_is_solid(tmp_path):
    """Une chute régulière : ne rien détenir bat « acheter et garder » sans hasard."""
    closes = 20_000 * np.exp(-0.004 * np.arange(1000))
    lab = Lab(tmp_path, FakeExchange(candles_from(closes, closes)))
    lab.sync("BTCUSDT", "1d")
    end = lab.describe("BTCUSDT", "1d")["end"] / 1000
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("agent_trader.lab.time.time", lambda: end)
        run = lab.backtest(Request("BTCUSDT", "cash", {}))
        assert write(lab, run, decision="paper_trade")["decision"] == "paper_trade"


def test_what_followed_ignores_the_vault():
    """Deux coffres différents, même tendance finale : la partie « passé » est identique."""
    candles = random_walk(1000, seed=4)
    start = int(candles.open_time[635])
    states = []
    for factor in (0.5, 0.4):
        closes = candles.close.copy()
        closes[635:] = closes[634] * factor * np.exp(-0.002 * np.arange(365))
        moved = candles_from(closes, closes)
        states.append(current_state(moved, start))
    assert states[0]["trend"] == states[1]["trend"] == "down"
    assert states[0]["what_followed_before_vault"] == states[1]["what_followed_before_vault"]


def test_reports_in_the_terminal(lab, monkeypatch, capsys):
    monkeypatch.setattr(cli, "Lab", lambda: lab)
    monkeypatch.setattr(cli.sys.stdout, "isatty", lambda: True, raising=False)
    assert cli.main(["report", "list"]) == 0
    assert "Aucun rapport" in capsys.readouterr().out
    write(lab, lab.backtest(SMA))
    assert cli.main(["report", "list"]) == 0
    assert QUESTION in capsys.readouterr().out
    assert cli.main(["report", "show", "1"]) == 0
    assert "# Rapport n° 1 : BTCUSDT" in capsys.readouterr().out
    assert cli.main(["report", "show", "9"]) == UsageError.exit_code
    assert cli.main(["analyze", "BTCUSDT"]) == 0
    assert "Dernière bougie connue" in capsys.readouterr().out
