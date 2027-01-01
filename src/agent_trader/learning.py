"""Carnet de leçons : le moteur les tire au sort, puis les juge (ADR 0014)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import combinations

import numpy as np

from .errors import RefusedError, UsageError
from .journal import Journal

ARM = 6  # défis avec, et autant sans, avant l'unique jugement
MAX_TESTING = 3
LEVEL = 0.05
SEED = 1
REASONING = ("good", "bad", "cannot_tell")
MIN_LESSON, MAX_LESSON = 10, 200


@dataclass(frozen=True)
class Measure:
    label: str
    better: int  # +1 : plus haut est mieux ; -1 : plus bas est mieux
    unit: str


MEASURES = {
    "blind_minutes": Measure("Plus long moment sans regarder le marché", -1, "minutes"),
    "fees": Measure("Frais payés, en part du capital", -1, "share"),
    "drawdown": Measure("Pire baisse pendant le défi", -1, "share"),
    "advantage": Measure("Écart avec « acheter et garder »", 1, "share"),
}


def measure(sprint: Mapping, events: Sequence[Mapping]) -> dict | None:
    """Mesures d'un défi, ou `None` s'il ne peut pas servir de preuve."""
    result = sprint["result"] or {}
    valued = [event for event in events if "value" in event]
    if sprint["stop_requested"] or "final" not in result or not valued:
        return None
    values = np.array([sprint["capital"], *(event["value"] for event in valued), result["final"]])
    looks = [events[0]["time"], *(event["time"] for event in events if event["kind"] == "view")]
    if not result["reached"]:
        looks.append(events[0]["time"] + sprint["minutes"] * 60)
    return {
        "blind_minutes": max(0.0, float(np.diff(looks).max()) / 60) if len(looks) > 1 else 0.0,
        "fees": result["fees"] / sprint["capital"],
        "drawdown": float((1 - values / np.maximum.accumulate(values)).max()),
        "advantage": (result["final"] - valued[-1]["hold"]) / sprint["capital"],
    }


def chance(given: Sequence[float], withheld: Sequence[float], better: int) -> float:
    """Part des répartitions possibles au moins aussi favorables : test de permutation exact."""
    values = better * np.array([*given, *withheld], dtype=float)
    groups = np.array(list(combinations(range(len(values)), len(given))))
    sums = values[groups].sum(axis=1)
    return float(np.mean(sums >= sums[0] - 1e-12))


def confirmed(journal: Journal) -> list[str]:
    """Leçons confirmées, prêtes à être données à l'agent qui a un carnet."""
    return [lesson["text"] for lesson in notebook(journal) if lesson["status"] == "confirmed"]


def notebook(journal: Journal) -> list[dict]:
    """Toutes les leçons, de la plus ancienne à la plus récente, avec leur état recalculé."""
    lessons = journal.lessons()
    if not lessons:
        return []
    proofs = []
    for sprint in reversed(journal.sprints()):
        if not sprint.get("lessons") or sprint["ended_at"] is None:
            continue
        measured = measure(sprint, journal.sprint_events(sprint["sprint_id"]))
        if measured:
            proofs.append((sprint["lessons"], measured))
    return [_judge(rank, lesson, proofs) for rank, lesson in enumerate(lessons, 1)]


def _judge(rank: int, lesson: Mapping, proofs: Sequence[tuple[Mapping, Mapping]]) -> dict:
    number = lesson["lesson_id"]
    given, withheld = (
        [measured for arms, measured in proofs if number in arms[arm]][:ARM]
        for arm in ("given", "withheld")
    )
    kind = MEASURES[lesson["measure"]]
    judged = {
        **lesson,
        "label": kind.label,
        "unit": kind.unit,
        "status": "testing",
        "given": len(given),
        "withheld": len(withheld),
        "needed": ARM,
        "threshold": LEVEL / rank,
        "chance": None,
        "harmful": None,
        "with_lesson": _mean(given, lesson["measure"]),
        "without_lesson": _mean(withheld, lesson["measure"]),
        "advantage_with": _mean(given, "advantage"),
        "advantage_without": _mean(withheld, "advantage"),
    }
    if len(given) == len(withheld) == ARM:

        def odds(name: str, better: int) -> float:
            return chance([m[name] for m in given], [m[name] for m in withheld], better)

        judged["chance"] = odds(lesson["measure"], kind.better)
        judged["harmful"] = odds("advantage", -1) < LEVEL
        helps = judged["chance"] < judged["threshold"] and not judged["harmful"]
        judged["status"] = "confirmed" if helps else "rejected"
    if lesson["refused_at"] is not None:
        judged["status"] = "refused"
    return judged


def _mean(rows: Sequence[Mapping], name: str) -> float | None:
    return float(np.mean([row[name] for row in rows])) if rows else None


def assign(journal: Journal) -> dict:
    """Leçons du prochain défi. Celles à vérifier sont tirées au sort, par paires de défis."""
    arms = {"given": [], "withheld": [], "seed": SEED}
    draw = len(journal.sprints()) + 1
    for lesson in notebook(journal):
        number = lesson["lesson_id"]
        if lesson["status"] == "confirmed":
            arms["given"].append(number)
        elif lesson["status"] == "testing":
            ahead = lesson["given"] - lesson["withheld"]
            if ahead == 0:
                entropy = np.random.SeedSequence([SEED, draw, number])
                ahead = 1 if np.random.Generator(np.random.PCG64(entropy)).random() < 0.5 else -1
            arms["withheld" if ahead > 0 else "given"].append(number)
    return arms


def check_lesson(journal: Journal, text: str, name: str | None) -> dict:
    """Leçon prête à être enregistrée, ou un refus expliqué."""
    text = " ".join(text.split())
    if not MIN_LESSON <= len(text) <= MAX_LESSON:
        raise UsageError(f"Leçon : entre {MIN_LESSON} et {MAX_LESSON} caractères.")
    if name not in MEASURES:
        raise UsageError(f"measure doit être l'un de : {', '.join(MEASURES)}")
    known = notebook(journal)
    if any(lesson["text"].casefold() == text.casefold() for lesson in known):
        raise RefusedError("Cette leçon est déjà dans le carnet.")
    if sum(lesson["status"] == "testing" for lesson in known) >= MAX_TESTING:
        raise RefusedError(
            f"{MAX_TESTING} leçons sont déjà à vérifier. Écris ton bilan sans nouvelle leçon."
        )
    return {"text": text, "measure": name}
