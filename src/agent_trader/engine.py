"""Moteur de backtest : seule source des chiffres (ADR 0001, 0002, 0003).

Une décision prise à la clôture de la bougie `t` est exécutée à l'ouverture de `t + 1`.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .errors import DataError, LabError, UsageError
from .model import Candles, Instrument, MarketView
from .strategies import Strategy


@dataclass(frozen=True)
class Costs:
    """Coûts par ordre, en fraction du prix ou du montant."""

    fee_rate: float = 0.001
    half_spread: float = 0.0001
    slippage: float = 0.0002

    def __post_init__(self) -> None:
        for name, value in vars(self).items():
            if not (math.isfinite(value) and 0 <= value < 0.5):
                raise UsageError(f"Coût invalide : {name}={value}")

    @property
    def impact(self) -> float:
        return self.half_spread + self.slippage


@dataclass(frozen=True)
class Trade:
    time: int
    side: str
    quantity: float
    price: float
    fee: float
    impact_cost: float


@dataclass(frozen=True)
class Backtest:
    """Trajectoire du capital, en montant valorisé au cours de clôture."""

    capital: float
    open_time: np.ndarray
    equity: np.ndarray
    exposure: np.ndarray
    trades: tuple[Trade, ...]
    rejected_orders: int


def run_backtest(
    candles: Candles,
    strategy: Strategy,
    instrument: Instrument,
    costs: Costs,
    capital: float,
    first: int = 0,
) -> Backtest:
    """Simule de la bougie `first` à la dernière ; les précédentes servent d'historique."""
    total = len(candles)
    if not 0 <= first < total:
        raise DataError("Aucune bougie dans la période demandée")
    if not (math.isfinite(capital) and capital > 0):
        raise UsageError("Le capital doit être positif")

    step = instrument.lot_step
    cash = float(capital)
    lots = 0  # position en nombre entier de lots : aucune dérive d'arrondi
    trades: list[Trade] = []
    rejected = 0
    equity = np.empty(total - first)
    exposure = np.empty(total - first)

    def exposure_at(price: float) -> float:
        held = lots * step * price
        return held / (cash + held) if lots else 0.0

    def decide(t: int) -> float | None:
        stop = t + 1
        target = strategy.decide(
            MarketView(
                candles.open_time[:stop],
                candles.open[:stop],
                candles.high[:stop],
                candles.low[:stop],
                candles.close[:stop],
                candles.volume[:stop],
                exposure_at(float(candles.close[t])),
            )
        )
        if target is None:
            return None
        if not (math.isfinite(target) and 0 <= target <= 1):
            raise LabError(f"Exposition demandée hors de [0, 1] : {target}")
        return float(target)

    pending = decide(first - 1) if first else None
    for t in range(first, total):
        if pending is not None:
            market = float(candles.open[t])
            held = lots * step * market
            delta = pending * (cash + held) - held
            if delta > 0:
                price = market * (1 + costs.impact)
                wanted = math.floor(min(delta, cash) / (price * (1 + costs.fee_rate)) / step)
            else:
                price = market * (1 - costs.impact)
                wanted = lots if pending == 0 else math.floor(-delta / market / step)
            quantity = wanted * step
            notional = quantity * price
            if wanted and notional >= instrument.min_notional:
                fee = notional * costs.fee_rate
                side = "buy" if delta > 0 else "sell"
                if side == "buy":
                    cash = max(0.0, cash - notional - fee)
                    lots += wanted
                else:
                    cash += notional - fee
                    lots -= wanted
                impact_cost = quantity * abs(price - market)
                trades.append(
                    Trade(int(candles.open_time[t]), side, quantity, price, fee, impact_cost)
                )
            elif delta != 0:
                rejected += 1

        close = float(candles.close[t])
        equity[t - first] = cash + lots * step * close
        exposure[t - first] = exposure_at(close)
        pending = decide(t) if t + 1 < total else None

    return Backtest(
        float(capital), candles.open_time[first:], equity, exposure, tuple(trades), rejected
    )
