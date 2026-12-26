"""Bougies en fichiers `.npz` locaux, remplacés de façon atomique."""

from __future__ import annotations

import os
import re
import tempfile
import zipfile
from pathlib import Path

import numpy as np

from ..errors import DataError, UsageError
from ..model import INTERVAL_MS, PRICE_FIELDS, Candles, Instrument
from . import quality, sources


class CandleStore:
    def __init__(self, root: Path) -> None:
        self.root = root

    def _path(self, symbol: str, interval: str) -> Path:
        if not re.fullmatch(r"[A-Z0-9]{5,20}", symbol):
            raise UsageError(f"Marché invalide : {symbol!r} (exemple : BTCUSDT)")
        if interval not in INTERVAL_MS:
            raise UsageError(f"Intervalle inconnu : {interval}. Choix : {', '.join(INTERVAL_MS)}")
        return self.root / f"{symbol}-{interval}.npz"

    def available(self) -> list[tuple[str, str]]:
        names = (path.stem.rpartition("-") for path in sorted(self.root.glob("*.npz")))
        return [(symbol, interval) for symbol, _, interval in names if interval in INTERVAL_MS]

    def load(self, symbol: str, interval: str) -> tuple[Candles, Instrument]:
        path = self._path(symbol, interval)
        try:
            with np.load(path, allow_pickle=False) as file:
                columns = {name: file[name] for name in PRICE_FIELDS}
                candles = Candles(symbol, interval, file["open_time"], **columns)
                lot_step, min_notional = (float(value) for value in file["instrument"])
        except FileNotFoundError:
            raise DataError(
                f"Pas de données {symbol} {interval}. "
                f"Lancez : trader data sync {symbol} --interval {interval}"
            ) from None
        except (OSError, KeyError, ValueError, zipfile.BadZipFile) as error:
            raise DataError(f"Fichier de données illisible : {path.name}") from error
        return candles, Instrument(symbol, lot_step, min_notional)

    def save(self, candles: Candles, instrument: Instrument) -> None:
        quality.validate(candles)
        path = self._path(candles.symbol, candles.interval)
        self.root.mkdir(parents=True, exist_ok=True)
        handle, temporary = tempfile.mkstemp(dir=self.root, suffix=".tmp")
        try:
            with os.fdopen(handle, "wb") as file:
                np.savez_compressed(
                    file,
                    open_time=candles.open_time,
                    instrument=np.array([instrument.lot_step, instrument.min_notional]),
                    **{name: getattr(candles, name) for name in PRICE_FIELDS},
                )
            os.replace(temporary, path)
        except BaseException:
            Path(temporary).unlink(missing_ok=True)
            raise

    def sync(self, symbol: str, interval: str, fetch: sources.Fetch = sources.fetch_json) -> int:
        """Complète les données locales ; renvoie le nombre de bougies ajoutées.

        Chaque lot est enregistré : une synchro interrompue reprend où elle s'est arrêtée.
        """
        known = self.load(symbol, interval)[0] if self._path(symbol, interval).exists() else None
        since = int(known.open_time[-1]) + known.step_ms if known else None
        instrument = sources.binance_instrument(symbol, fetch)
        added = 0
        for batch in sources.binance_candles(symbol, interval, since, fetch):
            known = known.extend(batch) if known else batch
            self.save(known, instrument)
            added += len(batch)
        return added
