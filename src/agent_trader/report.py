"""Rapport d'aide à la décision : le moteur écrit les chiffres, l'agent les commente (ADR 0010)."""

from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import UTC, datetime

from .errors import RefusedError
from .robustness import LUCK_LIMIT

DECISIONS = {
    "do_nothing": "Ne rien faire : garder votre situation actuelle.",
    "keep_researching": "Chercher encore avant de décider.",
    "paper_trade": "Essayer en argent fictif, sans argent réel.",
}
SECTIONS = {
    "answer": "Réponse",
    "reasons": "Pourquoi",
    "against": "Arguments contre",
    "unknowns": "Ce qu'on ne sait pas",
    "change_if": "Ce qui ferait changer d'avis",
}
VERDICTS = {
    "above": "au-dessus d'acheter et garder",
    "below": "en dessous d'acheter et garder",
    "inconclusive": "non concluant",
}
TRENDS = {"up": "hausse", "down": "baisse", "mixed": "indécise"}
LEVELS = {"low": "faible", "normal": "normale", "high": "forte"}
NAMES = {
    "cash": "ne pas investir",
    "buy_hold": "acheter et garder",
    "sma_cross": "suivre la tendance, moyennes",
    "breakout": "suivre la tendance, cassure",
    "random": "au hasard",
}
MISSING = "non disponible"

_REFERENCE = re.compile(r"\{([^{}]*)\}")
_PERCENT = re.compile(r"[%‰]|\bpour[ -]?cents?\b|\bper ?cent\b", re.IGNORECASE)


def _number(pattern: str, value: float) -> str:
    return format(value, pattern).replace(".", ",").replace("-", "−")


def change(value: float | None) -> str:
    """Variation signée, en pourcentage."""
    return MISSING if value is None else f"{_number('+.1f', value * 100)} %"


def share(value: float | None) -> str:
    return MISSING if value is None else f"{_number('.0f', value * 100)} %"


def money(value: float) -> str:
    return f"{_number('.2f', value)} $"


def run_figures(run: Mapping, critique: Mapping) -> dict[str, str]:
    """Valeurs citables d'un run, déjà mises en forme. La clé est le nom de la référence."""
    result, benchmark = run["result"], run["benchmark"]
    advantage, luck = run["comparison"]["annual_advantage"], critique["luck_check"]
    periods = critique["periods"]
    ahead = sum(row["strategy_return"] > row["benchmark_return"] for row in periods)
    figures = {
        "capital": money(run["capital"]),
        "final_equity": money(result["final_equity"]),
        "total_return": change(result["total_return"]),
        "max_drawdown": change(result["max_drawdown"]),
        "trades": str(result["trades"]),
        "hold_final_equity": money(benchmark["final_equity"]),
        "hold_total_return": change(benchmark["total_return"]),
        "hold_max_drawdown": change(benchmark["max_drawdown"]),
        **{f"advantage_{key}": change(advantage[key]) for key in ("p10", "p50", "p90")},
        "luck_probability": f"{_number('.1f', luck['adjusted_p_value'] * 100)} %",
        "trials": str(luck["trials"]),
        "periods_ahead": str(ahead),
        "periods": str(len(periods)),
    }
    for prefix, side in (("", "strategy"), ("hold_", "benchmark")):
        risk = critique["one_year_risk"][side][0]
        for key, value in risk["return"].items():
            figures[f"{prefix}year_{key}"] = change(value)
            figures[f"{prefix}year_{key}_equity"] = money(run["capital"] * (1 + value))
        figures[f"{prefix}year_loss_probability"] = share(risk["probability_of_loss"])
        figures[f"{prefix}year_drop_half_probability"] = share(risk["probability_of_50pct_drop"])
    return figures | {f"param_{name}": f"{value:g}" for name, value in run["params"].items()}


def market_figures(followed: Mapping | None) -> dict[str, str]:
    """Ce qui a suivi, avant le coffre, quand la tendance était la même."""
    if followed is None:
        return {}
    return {
        **{f"next_month_{key}": change(followed[key]) for key in ("p10", "p50", "p90")},
        "independent_months": str(followed["independent_months"]),
    }


def lived_figures(lived: Mapping | None, capital: float) -> dict[str, str]:
    if lived is None:
        return {}
    return {
        "worst_lived_equity": money(capital * (1 + lived["worst"]["return"])),
        "median_lived_equity": money(capital * (1 + lived["median_return"])),
        "best_lived_equity": money(capital * (1 + lived["best"]["return"])),
        "lived_loss_share": share(lived["share_of_loss"]),
    }


def fill(name: str, text: str, figures: Mapping[str, str], symbol: str) -> str:
    """Remplace les références ; refuse tout chiffre que l'agent aurait tapé lui-même."""
    if any(not char.isprintable() and char != "\n" for char in text):
        raise RefusedError(f"{name} : caractère de contrôle interdit.")
    prose = _REFERENCE.sub(" ", text)
    if "{" in prose or "}" in prose:
        raise RefusedError(f"{name} : accolade isolée. Une référence s'écrit {{r1.total_return}}.")
    prose = re.sub(rf"\bP(10|50|90)\b|\b{re.escape(symbol)}\b", " ", prose)
    typed = [word for word in prose.split() if any(char.isnumeric() for char in word)]
    typed += _PERCENT.findall(prose)
    if typed:
        raise RefusedError(
            f"{name} : chiffres tapés à la main ({', '.join(typed[:5])}). Citez une valeur du "
            "moteur, par exemple {r1.max_drawdown}, ou écrivez la phrase sans chiffre."
        )
    unknown = [key for key in _REFERENCE.findall(text) if key not in figures]
    if unknown:
        raise RefusedError(
            f"{name} : référence inconnue ({', '.join(unknown[:5])}). "
            f"Disponibles : {', '.join(sorted(figures))}"
        )
    return _REFERENCE.sub(lambda match: figures[match[1]], text).strip()


def render(report: Mapping) -> str:
    """Rapport en Markdown, à partir de ce qui a été gardé au journal."""
    lines = [
        f"# Rapport n° {report['report_id']} : {report['symbol']}",
        "",
        f"Écrit le {_day(report['created_at'])}. Argent fictif, pas un conseil financier.",
        "",
        f"**Question :** {report['question']}",
        "",
        f"**Décision proposée :** {DECISIONS[report['decision']]}",
        "",
        f"**Confiance de l'agent :** {share(report['confidence'])} (son avis, pas un calcul).",
        "",
        *_section(report, "answer"),
        *_lived(report),
        *_today(report["today"]),
        *_scenarios(report["runs"]),
        *_tests(report["runs"]),
    ]
    for name in ("reasons", "against", "unknowns", "change_if"):
        lines += _section(report, name)
    runs = ", ".join(f"r{index} = {run['run_id']}" for index, run in _numbered(report["runs"]))
    lines += [
        "## Pour vérifier",
        "",
        f"Runs : {runs}. Détail avec `trader runs show` et `trader robustness`.",
        "Les chiffres viennent du moteur. Les phrases sont de l'agent.",
    ]
    return "\n".join(lines)


def _section(report: Mapping, name: str) -> list[str]:
    return [f"## {SECTIONS[name]}", "", report["texts"][name], ""]


def _lived(report: Mapping) -> list[str]:
    lived = report.get("lived_years")  # absent des rapports antérieurs à la version 0.6.0
    if lived is None:
        return []
    capital, values = report["capital"], lived_figures(lived, report["capital"])
    worst, best = (
        f"{_day(lived[key]['start'])} au {_day(lived[key]['end'])}" for key in ("worst", "best")
    )
    return [
        "## Le pire et le meilleur déjà vécus",
        "",
        f"Ce que {money(capital)} sont devenus en un an, en gardant ce marché, hors frais :",
        "",
        f"- **Pire année : {values['worst_lived_equity']}** ({worst})",
        f"- Année du milieu : {values['median_lived_equity']}",
        f"- Meilleure année : {values['best_lived_equity']} ({best})",
        f"- Années finies en perte : {values['lived_loss_share']}",
        "",
        f"Toutes les périodes d'un an du {_day(lived['start'])} au {_day(lived['end'])}. L'avenir "
        f"peut être pire : la vraie limite basse est {money(0)}.",
        "",
    ]


def _today(today: Mapping | None) -> list[str]:
    if today is None:
        return ["## Le marché aujourd'hui", "", "Marché anonyme : état actuel caché.", ""]
    low, high = (share(-value) for value in reversed(today["drawdown_from_peak_between"]))
    lines = [
        f"## Le marché au {_day(today['as_of'])}",
        "",
        f"- Tendance : {TRENDS[today['trend']]}",
        f"- Volatilité : {LEVELS[today['volatility_level']]} pour ce marché",
        f"- Baisse depuis le sommet : entre {low} et {high}",
    ]
    if past := today["what_followed_before_vault"]["same_trend"]:
        lines.append(
            f"- Dans le passé, après la même tendance, le mois suivant : {change(past['p50'])} au "
            f"milieu, {change(past['p10'])} à {change(past['p90'])} dans 8 cas sur 10 "
            f"({past['independent_months']} mois indépendants)"
        )
    return [*lines, ""]


def _scenarios(runs: list[Mapping]) -> list[str]:
    capital = runs[0]["figures"]["capital"]
    lines = [
        f"## Un an possible, en partant de {capital}",
        "",
        "| Choix | Mauvaise année | Année du milieu | Bonne année | Risque de finir en perte "
        "| Risque de chute de moitié depuis un sommet |",
        "|---|---|---|---|---|---|",
        f"| Ne pas investir | {capital} | {capital} | {capital} | 0 % | 0 % |",
    ]
    holds = {}
    for index, run in _numbered(runs):
        row = (f"Acheter et garder (période de r{index})", "hold_", run)
        holds.setdefault((run["start"], run["end"], run["interval"]), row)
    tested = [(_label(index, run), "", run) for index, run in _numbered(runs)]
    for label, prefix, run in [*holds.values(), *tested]:
        values = [
            run["figures"][f"{prefix}year_{key}"]
            for key in (
                "p10_equity",
                "p50_equity",
                "p90_equity",
                "loss_probability",
                "drop_half_probability",
            )
        ]
        lines.append(f"| {label} | {' | '.join(values)} |")
    return [
        *lines,
        "",
        "Une année sur dix est **pire** que la mauvaise, une sur dix est meilleure que la bonne. "
        "Années simulées à partir du passé : l'avenir peut être pire.",
        "",
    ]


def _tests(runs: list[Mapping]) -> list[str]:
    lines = [
        "## Ce que disent les tests",
        "",
        "| Test | Période | Résultat | Acheter et garder | Pire baisse | Avance par an, "
        "P50 (P10 à P90) | Lecture | Chance seule |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for index, run in _numbered(runs):
        item = run["figures"]
        lines.append(
            f"| {_label(index, run)} | {_day(run['start'])} au {_day(run['end'])} "
            f"| {item['total_return']} | {item['hold_total_return']} | {item['max_drawdown']} "
            f"| {item['advantage_p50']} ({item['advantage_p10']} à {item['advantage_p90']}) "
            f"| {VERDICTS[run['verdict']]} | {item['luck_probability']} |"
        )
    lines += [
        "",
        f"« Chance seule » : probabilité d'un résultat aussi bon sans avantage réel, après "
        f"{runs[0]['figures']['trials']} essai(s) dans ce labo. Au-dessus de "
        f"{share(LUCK_LIMIT)}, il ne compte pas.",
        "",
    ]
    alerts = [
        f"- Alerte r{index} : {text}" for index, run in _numbered(runs) for text in run["warnings"]
    ]
    return [*lines, *alerts, ""] if alerts else lines


def _numbered(runs: list[Mapping]) -> list[tuple[int, Mapping]]:
    return list(enumerate(runs, 1))


def _label(index: int, run: Mapping) -> str:
    params = ", ".join(f"{name}={value:g}" for name, value in run["params"].items())
    name = NAMES.get(run["strategy"], run["strategy"])
    return f"r{index} : {name} {run['interval']}" + (f" ({params})" if params else "")


def _day(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, UTC).strftime("%Y-%m-%d")
