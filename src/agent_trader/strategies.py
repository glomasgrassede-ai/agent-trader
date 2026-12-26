"""Stratégies de référence, déclarées dans un catalogue unique.

Une stratégie renvoie l'exposition voulue (0 = liquide, 1 = tout investi), ou `None`
pour ne rien faire.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Protocol

import numpy as np

from .errors import UsageError
from .model import MarketView


class Strategy(Protocol):
    def decide(self, view: MarketView) -> float | None: ...


@dataclass(frozen=True)
class Param:
    name: str
    default: float
    low: float
    high: float
    integer: bool = True


@dataclass(frozen=True)
class StrategySpec:
    name: str
    description: str
    build: Callable[..., Strategy]
    params: tuple[Param, ...] = ()


def _toggle(view: MarketView, invested: bool) -> float | None:
    if invested and view.exposure == 0:
        return 1.0
    if not invested and view.exposure > 0:
        return 0.0
    return None


class Cash:
    def decide(self, view: MarketView) -> float | None:
        return None


class BuyAndHold:
    def decide(self, view: MarketView) -> float | None:
        return _toggle(view, True)


@dataclass(frozen=True)
class SmaCross:
    fast: int
    slow: int

    def __post_init__(self) -> None:
        if self.fast >= self.slow:
            raise UsageError("sma_cross : `fast` doit être inférieur à `slow`")

    def decide(self, view: MarketView) -> float | None:
        if len(view.close) < self.slow:
            return None
        fast = view.close[-self.fast :].mean()
        slow = view.close[-self.slow :].mean()
        return _toggle(view, bool(fast > slow))


@dataclass(frozen=True)
class Breakout:
    entry: int
    exit: int

    def decide(self, view: MarketView) -> float | None:
        if len(view.close) <= max(self.entry, self.exit):
            return None
        close = view.close[-1]
        if view.exposure == 0:
            return 1.0 if close > view.high[-self.entry - 1 : -1].max() else None
        return 0.0 if close < view.low[-self.exit - 1 : -1].min() else None


@dataclass(frozen=True)
class RandomSwitch:
    """Témoin sans information : change d'avis au hasard."""

    switch: float
    seed: int

    def decide(self, view: MarketView) -> float | None:
        entropy = np.random.SeedSequence([self.seed, int(view.open_time[-1])])
        if np.random.Generator(np.random.PCG64(entropy)).random() >= self.switch:
            return None
        return 0.0 if view.exposure > 0 else 1.0


STRATEGIES: dict[str, StrategySpec] = {
    spec.name: spec
    for spec in (
        StrategySpec("cash", "Ne rien acheter.", Cash),
        StrategySpec("buy_hold", "Acheter au début et garder.", BuyAndHold),
        StrategySpec(
            "sma_cross",
            "Investi quand la moyenne courte dépasse la moyenne longue.",
            SmaCross,
            (Param("fast", 20, 1, 1000), Param("slow", 100, 2, 2000)),
        ),
        StrategySpec(
            "breakout",
            "Achète au-dessus du plus haut récent, vend sous le plus bas récent.",
            Breakout,
            (Param("entry", 55, 1, 2000), Param("exit", 20, 1, 2000)),
        ),
        StrategySpec(
            "random",
            "Témoin : entre et sort au hasard.",
            RandomSwitch,
            (Param("switch", 0.05, 0, 1, integer=False), Param("seed", 1, 0, 2**31 - 1)),
        ),
    )
}


def resolve(name: str, overrides: Mapping[str, float]) -> tuple[Strategy, dict[str, float]]:
    """Construit une stratégie et renvoie ses paramètres complets."""
    spec = STRATEGIES.get(name)
    if spec is None:
        raise UsageError(f"Stratégie inconnue : {name}. Choix : {', '.join(STRATEGIES)}")
    unknown = set(overrides) - {param.name for param in spec.params}
    if unknown:
        raise UsageError(f"{name} : paramètre inconnu : {', '.join(sorted(unknown))}")
    values: dict[str, float] = {}
    for param in spec.params:
        value = float(overrides.get(param.name, param.default))
        if not param.low <= value <= param.high or (param.integer and value != int(value)):
            kind = "entier " if param.integer else ""
            raise UsageError(
                f"{name} : {param.name} doit être {kind}entre {param.low} et {param.high}"
            )
        values[param.name] = int(value) if param.integer else value
    return spec.build(**values), values
