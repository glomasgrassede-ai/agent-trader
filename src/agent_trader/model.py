"""Types partagés : bougies, instrument, vue du marché."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

import numpy as np

from .errors import DataError

DAY_MS = 86_400_000
INTERVAL_MS = {"1h": 3_600_000, "4h": 14_400_000, "1d": DAY_MS}
STEP_MS = {"1m": 60_000, **INTERVAL_MS}  # la minute ne sert qu'aux défis
PRICE_FIELDS = ("open", "high", "low", "close", "volume")


@dataclass(frozen=True)
class Instrument:
    """Règles de la plateforme pour un marché au comptant."""

    symbol: str
    lot_step: float
    min_notional: float


@dataclass(frozen=True)
class Candles:
    """Bougies clôturées, triées par heure d'ouverture (ms UTC), en lecture seule."""

    symbol: str
    interval: str
    open_time: np.ndarray
    open: np.ndarray
    high: np.ndarray
    low: np.ndarray
    close: np.ndarray
    volume: np.ndarray

    def __post_init__(self) -> None:
        if self.interval not in STEP_MS:
            raise DataError(f"Intervalle inconnu : {self.interval}")
        times = np.array(self.open_time, dtype=np.int64)
        times.setflags(write=False)
        object.__setattr__(self, "open_time", times)
        for name in PRICE_FIELDS:
            values = np.array(getattr(self, name), dtype=np.float64)
            if values.shape != times.shape:
                raise DataError(f"Colonne {name} : longueur différente des dates")
            values.setflags(write=False)
            object.__setattr__(self, name, values)

    def __len__(self) -> int:
        return len(self.open_time)

    @property
    def step_ms(self) -> int:
        return STEP_MS[self.interval]

    def slice(self, start: int, stop: int) -> Candles:
        columns = {name: getattr(self, name)[start:stop] for name in PRICE_FIELDS}
        return Candles(self.symbol, self.interval, self.open_time[start:stop], **columns)

    def extend(self, other: Candles) -> Candles:
        columns = {
            name: np.concatenate([getattr(self, name), getattr(other, name)])
            for name in ("open_time", *PRICE_FIELDS)
        }
        return Candles(self.symbol, self.interval, **columns)

    def before(self, end_ms: int) -> Candles:
        """Bougies entièrement clôturées à `end_ms`."""
        stop = int(np.searchsorted(self.open_time, end_ms - self.step_ms, side="right"))
        return self.slice(0, stop)

    def fingerprint(self) -> str:
        digest = hashlib.sha256(f"{self.symbol}|{self.interval}".encode())
        digest.update(self.open_time.astype("<i8").tobytes())
        for name in PRICE_FIELDS:
            digest.update(getattr(self, name).astype("<f8").tobytes())
        return digest.hexdigest()[:16]


@dataclass(frozen=True, slots=True)
class MarketView:
    """Ce qu'une stratégie voit à la clôture d'une bougie : le passé, jamais la suite."""

    open_time: np.ndarray
    open: np.ndarray
    high: np.ndarray
    low: np.ndarray
    close: np.ndarray
    volume: np.ndarray
    exposure: float
