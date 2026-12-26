"""Marchés anonymes : les vrais mouvements, sans nom, date ni niveau de prix (ADR 0008)."""

from __future__ import annotations

import numpy as np

from .errors import DataError
from .model import DAY_MS, Candles, Instrument

PREFIX = "BLIND"
WEEK_MS = 7 * DAY_MS
ORIGIN_MS = 946_684_800_000  # 2000-01-01, loin de toute date réelle de cotation
MIN_DAYS, MAX_DAYS = 730, 1460


def is_blind(symbol: str) -> bool:
    return symbol.startswith(PREFIX)


def anonymize(
    candles: Candles, name: str, rng: np.random.Generator
) -> tuple[Candles, Instrument, int]:
    """Extrait au hasard une fenêtre de 2 à 4 ans ; renvoie aussi son vrai début."""
    per_day = DAY_MS // candles.step_ms
    longest = min(MAX_DAYS * per_day, len(candles))
    shortest = MIN_DAYS * per_day
    if longest < shortest:
        raise DataError(f"{candles.symbol} : moins de 2 ans de données hors du coffre")
    length = int(rng.integers(shortest, longest + 1))
    start = int(rng.integers(0, len(candles) - length + 1))
    part = candles.slice(start, start + length)
    begin = int(part.open_time[0])
    # Décalage d'un nombre entier de semaines : les jours de la semaine restent exacts.
    shift = (begin - ORIGIN_MS) // WEEK_MS * WEEK_MS
    price, volume = 100 / part.open[0], 1 / part.volume.mean()
    hidden = Candles(
        name,
        part.interval,
        part.open_time - shift,
        part.open * price,
        part.high * price,
        part.low * price,
        part.close * price,
        part.volume * volume,
    )
    return hidden, Instrument(name, 1e-6, 5.0), begin
