import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import numpy as np
import pytest
import urllib3
from helpers import BINANCE_LIKE, START, candles_from, random_walk

from agent_trader.data import quality, sources
from agent_trader.data.store import CandleStore
from agent_trader.errors import DataError, UsageError
from agent_trader.model import DAY_MS, PRICE_FIELDS, Candles


class FakeExchange:
    """Binance et Kraken en mémoire ; la dernière bougie n'est pas clôturée."""

    def __init__(self, candles, now=None):
        self.candles = candles
        self.now = now or int(candles.open_time[-1]) + candles.step_ms // 2
        self.calls = []

    def __call__(self, url, params):
        self.calls.append((url.rsplit("/", 1)[1], dict(params)))
        if url.endswith("/time"):
            return {"serverTime": self.now}
        if url.endswith("/exchangeInfo"):
            filters = [
                {"filterType": "LOT_SIZE", "stepSize": "0.00001000"},
                {"filterType": "NOTIONAL", "minNotional": "5.00000000"},
            ]
            return {"symbols": [{"filters": filters}]}
        c = self.candles
        if url.endswith("/klines"):
            end = params.get("endTime", self.now)
            keep = (c.open_time >= params["startTime"]) & (c.open_time <= end)
            index = np.flatnonzero(keep & (c.open_time <= self.now))[: params["limit"]]
            return [
                [int(c.open_time[i]), *(str(getattr(c, name)[i]) for name in PRICE_FIELDS)]
                + [int(c.open_time[i]) + c.step_ms - 1]
                for i in index
            ]
        rows = [
            [int(c.open_time[i]) // 1000]
            + [str(getattr(c, name)[i]) for name in ("open", "high", "low", "close")]
            + ["0", str(c.volume[i]), 1]
            for i in range(len(c))
        ]
        return {"error": [], "result": {"XXBTZUSD": rows, "last": rows[-2][0]}}


def same(left: Candles, right: Candles) -> bool:
    return left.fingerprint() == right.fingerprint()


def test_download_pages_and_drops_the_open_candle():
    market = random_walk(2500)
    (fetched,) = sources.binance_candles("BTCUSDT", "1d", fetch=FakeExchange(market))
    assert same(fetched, market.slice(0, 2499))


def test_interrupted_sync_resumes(tmp_path, monkeypatch):
    monkeypatch.setattr(sources, "BATCH_PAGES", 1)
    market = random_walk(2500)
    exchange = FakeExchange(market)

    def cut(url, params):
        if params.get("startTime", 0) >= market.open_time[1000]:
            raise DataError("coupure")
        return exchange(url, params)

    store = CandleStore(tmp_path)
    with pytest.raises(DataError, match="coupure"):
        store.sync("BTCUSDT", "1d", cut)
    assert same(store.load("BTCUSDT", "1d")[0], market.slice(0, 1000))
    assert store.sync("BTCUSDT", "1d", exchange) == 1499
    assert same(store.load("BTCUSDT", "1d")[0], market.slice(0, 2499))


def test_sync_is_incremental(tmp_path):
    market = random_walk(1200)
    store = CandleStore(tmp_path)
    assert store.sync("BTCUSDT", "1d", FakeExchange(market.slice(0, 1000))) == 999
    exchange = FakeExchange(market)
    assert store.sync("BTCUSDT", "1d", exchange) == 200
    windows = [params for name, params in exchange.calls if name == "klines"]
    assert min(window["startTime"] for window in windows) == market.open_time[999]
    candles, instrument = store.load("BTCUSDT", "1d")
    assert same(candles, market.slice(0, 1199))
    assert instrument == BINANCE_LIKE
    assert store.sync("BTCUSDT", "1d", exchange) == 0
    assert [path.name for path in tmp_path.iterdir()] == ["BTCUSDT-1d.npz"]


def test_kraken_ignores_the_open_candle():
    market = random_walk(30)
    assert same(sources.kraken_daily("BTCUSDT", FakeExchange(market)), market.slice(0, 29))
    with pytest.raises(DataError):
        sources.kraken_daily("DOGEUSDT", FakeExchange(market))


def test_cross_check_measures_the_difference():
    market = random_walk(30)
    other = candles_from(market.open, market.close * 1.01)
    check = quality.cross_check(market, other)
    assert check["common_candles"] == 30
    assert check["median_difference"] == pytest.approx(1 - 1 / 1.01)


def test_gaps_are_reported_not_filled():
    market = random_walk(10)
    keep = np.array([0, 1, 2, 6, 7, 9])
    columns = {name: getattr(market, name)[keep] for name in ("open_time", *PRICE_FIELDS)}
    holed = Candles("BTCUSDT", "1d", **columns)
    quality.validate(holed)
    assert quality.gaps(holed) == [
        {"from": START + 3 * DAY_MS, "missing": 3},
        {"from": START + 8 * DAY_MS, "missing": 1},
    ]


@pytest.mark.parametrize(
    ("column", "value"),
    [("high", 1.0), ("low", 1e9), ("close", 0.0), ("open", float("nan")), ("volume", -1.0)],
)
def test_bad_candles_are_never_saved(tmp_path, column, value):
    market = random_walk(5)
    columns = {name: getattr(market, name).copy() for name in ("open_time", *PRICE_FIELDS)}
    columns[column][2] = value
    with pytest.raises(DataError):
        CandleStore(tmp_path).save(Candles("BTCUSDT", "1d", **columns), BINANCE_LIKE)
    assert list(tmp_path.iterdir()) == []


def test_duplicates_are_refused():
    market = random_walk(5)
    columns = {name: getattr(market, name)[[0, 1, 1, 2]] for name in ("open_time", *PRICE_FIELDS)}
    with pytest.raises(DataError):
        quality.validate(Candles("BTCUSDT", "1d", **columns))


def test_store_refuses_bad_names_and_corrupt_files(tmp_path):
    store = CandleStore(tmp_path)
    with pytest.raises(UsageError):
        store.load("../../etc", "1d")
    with pytest.raises(DataError, match="data sync"):
        store.load("BTCUSDT", "1d")
    (tmp_path / "BTCUSDT-1d.npz").write_bytes(b"PK\x03\x04 pas une archive")
    with pytest.raises(DataError, match="illisible"):
        store.load("BTCUSDT", "1d")


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    failures = 0
    status = 503
    connections = set()

    def do_GET(self):
        type(self).connections.add(self.client_address)
        failing = type(self).failures > 0
        type(self).failures -= 1
        body = b"detail" if failing else b'{"path": "%s"}' % self.path.encode()
        self.send_response(type(self).status if failing else 200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture
def server(monkeypatch):
    monkeypatch.setattr(Handler, "failures", 0)
    monkeypatch.setattr(Handler, "status", 503)
    monkeypatch.setattr(Handler, "connections", set())
    monkeypatch.setattr(sources.HTTP.connection_pool_kw["retries"], "backoff_factor", 0)
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        yield f"http://127.0.0.1:{server.server_port}/x"
        sources.HTTP.clear()
        server.shutdown()


def test_http_reuses_its_connection(server):
    for page in range(3):
        assert sources.fetch_json(server, {"page": page}) == {"path": f"/x?page={page}"}
    assert len(Handler.connections) == 1


def test_http_retries_a_temporary_failure(server):
    Handler.failures = 3
    assert sources.fetch_json(server, {}) == {"path": "/x"}
    Handler.failures = 4
    with pytest.raises(DataError, match="503 : detail"):
        sources.fetch_json(server, {})


def test_http_does_not_retry_a_refusal(server):
    Handler.failures, Handler.status = 1, 400
    with pytest.raises(DataError, match="400"):
        sources.fetch_json(server, {})
    assert Handler.failures == 0


def test_unreachable_source(monkeypatch):
    monkeypatch.setattr(sources.HTTP.connection_pool_kw["retries"], "backoff_factor", 0)
    with pytest.raises(DataError, match="injoignable"):
        sources.fetch_json("http://127.0.0.1:1/x", {})


def test_live_prices_give_up_quickly():
    slowest = (sources.LIVE["retries"].total + 1) * 10 + 1
    assert sources.LIVE["timeout"].connect_timeout + sources.LIVE["timeout"].read_timeout <= 10
    assert slowest <= 21
    with socket.create_server(("127.0.0.1", 0)) as silent:  # accepte, ne répond jamais
        address = f"http://127.0.0.1:{silent.getsockname()[1]}/x"
        quick = {"timeout": urllib3.Timeout(0.1), "retries": sources.LIVE["retries"]}
        started = time.monotonic()
        with pytest.MonkeyPatch.context() as patch, pytest.raises(DataError):
            patch.setattr(sources, "LIVE", quick)
            sources.fetch_live(address, {})
        assert time.monotonic() - started < 5
