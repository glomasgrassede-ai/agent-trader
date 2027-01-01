"""Sources publiques, sans clé API (ADR 0005). Seul module qui accède au réseau."""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import urllib3

from ..errors import DataError, UsageError
from ..model import INTERVAL_MS, Candles, Instrument

BINANCE = "https://api.binance.com/api/v3"
KRAKEN = "https://api.kraken.com/0/public"
KRAKEN_PAIRS = {"BTCUSDT": "XBTUSD", "ETHUSDT": "ETHUSD", "SOLUSDT": "SOLUSD"}
PAGE = 1000
WORKERS = 4
BATCH_PAGES = 16
HTTP = urllib3.PoolManager(
    maxsize=WORKERS,
    timeout=urllib3.Timeout(connect=20, read=30),
    headers={"User-Agent": "agent-trader", "Accept-Encoding": "gzip"},
    retries=urllib3.Retry(
        total=3,
        backoff_factor=1,
        status_forcelist=(429, 500, 502, 503, 504),
        raise_on_status=False,
        retry_after_max=60,
    ),
)
# En direct, un prix en retard ne sert à rien : mieux vaut une erreur rapide qu'une longue attente.
LIVE = {
    "timeout": urllib3.Timeout(connect=4, read=6),
    "retries": urllib3.Retry(total=1, backoff_factor=0.5, raise_on_status=False),
}

Fetch = Callable[[str, Mapping[str, object]], object]


def fetch_json(url: str, params: Mapping[str, object], **options) -> object:
    """GET avec connexions réutilisées : en ouvrir une par page rendait la synchro très lente."""
    try:
        response = HTTP.request("GET", url, fields=dict(params), **options)
        if response.status != 200:
            detail = response.data[:300].decode("utf-8", "replace")
            raise DataError(f"La source a répondu {response.status} : {detail}")
        return response.json()
    except (urllib3.exceptions.HTTPError, ValueError) as error:
        raise DataError(f"Source injoignable ou réponse illisible : {error}") from error


def fetch_live(url: str, params: Mapping[str, object]) -> object:
    """Comme `fetch_json`, mais abandonne en quelques secondes."""
    return fetch_json(url, params, **LIVE)


def binance_instrument(symbol: str, fetch: Fetch = fetch_json) -> Instrument:
    payload = fetch(f"{BINANCE}/exchangeInfo", {"symbol": symbol})
    filters = {item["filterType"]: item for item in payload["symbols"][0]["filters"]}
    return Instrument(
        symbol,
        float(filters["LOT_SIZE"]["stepSize"]),
        float(filters["NOTIONAL"]["minNotional"]),
    )


def binance_time(fetch: Fetch = fetch_json) -> int:
    return int(fetch(f"{BINANCE}/time", {})["serverTime"])


def binance_candles(
    symbol: str, interval: str, since_ms: int | None = None, fetch: Fetch = fetch_json
) -> Iterator[Candles]:
    """Bougies clôturées depuis `since_ms`, ou depuis l'ouverture du marché, par lots."""
    if interval not in INTERVAL_MS:
        raise UsageError(f"Intervalle inconnu : {interval}. Choix : {', '.join(INTERVAL_MS)}")
    url, base = f"{BINANCE}/klines", {"symbol": symbol, "interval": interval}
    now = binance_time(fetch)
    if since_ms is None:
        oldest = fetch(url, {**base, "startTime": 0, "limit": 1})
        if not oldest:
            raise DataError(f"Aucune donnée pour {symbol}")
        since_ms = int(oldest[0][0])

    span = PAGE * INTERVAL_MS[interval]

    def page(start: int) -> list:
        window = {"startTime": start, "endTime": start + span - 1, "limit": PAGE}
        return fetch(url, {**base, **window})

    starts = range(since_ms, now, span)
    with ThreadPoolExecutor(WORKERS) as pool:
        for first in range(0, len(starts), BATCH_PAGES):
            pages = pool.map(page, starts[first : first + BATCH_PAGES])
            rows = [row[:6] for rows in pages for row in rows if int(row[6]) < now]
            if rows:
                yield _from_rows(symbol, interval, rows)


def binance_quote(symbol: str, fetch: Fetch = fetch_json) -> tuple[float, float]:
    """Meilleur prix offert et demandé, en ce moment."""
    quote = fetch(f"{BINANCE}/ticker/bookTicker", {"symbol": symbol})
    return float(quote["bidPrice"]), float(quote["askPrice"])


def binance_minutes(symbol: str, count: int, fetch: Fetch = fetch_json) -> Candles:
    """Les dernières bougies d'une minute, celle en cours comprise."""
    query = {"symbol": symbol, "interval": "1m", "limit": count}
    return _from_rows(symbol, "1m", fetch(f"{BINANCE}/klines", query))


def kraken_daily(symbol: str, fetch: Fetch = fetch_json) -> Candles:
    """Les 720 derniers jours au plus, pour contrôler Binance avec une autre plateforme."""
    pair = KRAKEN_PAIRS.get(symbol)
    if pair is None:
        raise DataError(f"Pas de contrôle Kraken pour {symbol}")
    payload = fetch(f"{KRAKEN}/OHLC", {"pair": pair, "interval": 1440})
    if payload.get("error"):
        raise DataError(f"Kraken : {', '.join(payload['error'])}")
    result = payload["result"]
    last_closed = int(result["last"])
    series = next(value for key, value in result.items() if key != "last")
    rows = [
        [int(row[0]) * 1000, row[1], row[2], row[3], row[4], row[6]]
        for row in series
        if int(row[0]) <= last_closed
    ]
    return _from_rows(symbol, "1d", rows)


def _from_rows(symbol: str, interval: str, rows: list) -> Candles:
    times = np.array([int(row[0]) for row in rows], dtype=np.int64)
    prices = np.array([row[1:6] for row in rows], dtype=np.float64).reshape(len(rows), 5)
    return Candles(symbol, interval, times, *prices.T)
