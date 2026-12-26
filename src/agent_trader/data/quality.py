"""Contrôles de qualité. Une erreur bloque l'enregistrement ; un trou est signalé, jamais comblé."""

from __future__ import annotations

import numpy as np

from ..errors import DataError
from ..model import Candles


def validate(candles: Candles) -> None:
    if len(candles) == 0:
        raise DataError("Aucune bougie")
    if np.any(np.diff(candles.open_time) <= 0):
        raise DataError("Bougies en double ou dans le désordre")
    prices = np.stack([candles.open, candles.high, candles.low, candles.close])
    if not np.all(np.isfinite(prices)) or np.any(prices <= 0):
        raise DataError("Prix manquant, nul ou négatif")
    if np.any(candles.high < prices.max(axis=0)) or np.any(candles.low > prices.min(axis=0)):
        raise DataError("Bougie incohérente : un prix sort de l'intervalle bas-haut")
    if not np.all(np.isfinite(candles.volume)) or np.any(candles.volume < 0):
        raise DataError("Volume manquant ou négatif")


def gaps(candles: Candles) -> list[dict[str, int]]:
    """Trous de cotation : première bougie absente et nombre de bougies manquantes."""
    delta = np.diff(candles.open_time)
    return [
        {
            "from": int(candles.open_time[i]) + candles.step_ms,
            "missing": int(-(-delta[i] // candles.step_ms)) - 1,
        }
        for i in np.flatnonzero(delta > candles.step_ms)
    ]


def cross_check(candles: Candles, other: Candles) -> dict[str, float | int]:
    """Écart relatif des clôtures sur les dates communes."""
    _, left, right = np.intersect1d(candles.open_time, other.open_time, return_indices=True)
    if len(left) == 0:
        raise DataError("Aucune date commune entre les deux sources")
    difference = np.abs(candles.close[left] / other.close[right] - 1)
    return {
        "common_candles": len(left),
        "median_difference": float(np.median(difference)),
        "max_difference": float(difference.max()),
        "max_difference_at": int(candles.open_time[left][difference.argmax()]),
    }
