"""Offline tests for pmus_prop_capture (fake transport only, no network)."""
import json
import os
import sys
from datetime import datetime, timezone

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import pmus_prop_capture as pc  # noqa: E402
import pmus_client  # noqa: E402


NBA_MARKET = {
    "slug": "astatc-nba-lal-bos-2026-12-18-pts-lebron-gte25",
    "marketType": "props",
    "sportsMarketType": "basketball_player_points",
    "question": "LeBron James 25+ Points?",
    "gameStartTime": "2026-12-19T00:30:00Z",
    "orderPriceMinTickSize": 0.005,
    "minimumTradeQty": 1,
}

NHL_ONE_SIDED_MARKET = {
    "slug": "astatc-nhl-sea-pit-2026-12-18-goals-crosby-gte1",
    "marketType": "props",
    "sportsMarketType": "hockey_player_goals",
    "question": "Sidney Crosby 1+ Goals?",
    "gameStartTime": "2026-12-19T00:00:00Z",
    "orderPriceMinTickSize": 0.01,
    "minimumTradeQty": 5,
}

NFL_RAISING_MARKET = {
    "slug": "astatc-nfl-kc-buf-2026-12-20-passyd-mahomes-gte250",
    "marketType": "props",
    "sportsMarketType": "football_player_passing_yards",
    "question": "Patrick Mahomes 250+ Passing Yards?",
    "gameStartTime": "2026-12-20T21:25:00Z",
    "orderPriceMinTickSize": 0.01,
    "minimumTradeQty": 1,
}

NBA_BBO_RAW = {
    "marketData": {
        "bestBid": {"value": "0.8100"},
        "bestAsk": {"value": "0.8700"},
        "bidShares": "34000",
        "askShares": "35000",
        "bidDepth": 8,
        "askDepth": 10,
        "lastTradePx": {"value": "0.8000"},
        "openInterest": "21.0000",
        "state": "MARKET_STATE_OPEN",
        "lastPriceSample": {
            "longPx": {"value": "0.8000"},
            "shortPx": {"value": "0.2"},
            "ts": "2026-12-18T06:37:24.774074229Z",
        },
    }
}

NBA_BOOK_RAW = {
    "marketData": {
        "bids": [
            {"px": {"value": "0.8100"}, "qty": "7"},
            {"px": {"value": "0.8000"}, "qty": "371"},
            {"px": {"value": "0.7900"}, "qty": "127"},
        ],
        "offers": [
            {"px": {"value": "0.8700"}, "qty": "302"},
            {"px": {"value": "0.8800"}, "qty": "790"},
        ],
        "state": "MARKET_STATE_OPEN",
    }
}

EXPECTED_ROW_KEYS = [
    "t", "ts", "source", "kind", "slug", "scope", "smt", "market_type",
    "question", "game_start", "tick_size", "min_qty", "bid", "ask", "mid",
    "spread", "bid_size", "ask_size", "bid_levels", "ask_levels",
    "bid_shares_total", "ask_shares_total", "ob", "last", "oi", "state",
    "exchange_ts", "exchange_ts_src", "quote_ts", "quote_ts_src",
    "last_trade_ts", "ingest_ts", "recv_ts", "depth_unverified",
    "is_one_sided", "is_placeholder_cap",
]


def test_touch_extraction_duplicates_and_unsorted_ladders():
    unsorted_dup_book = {
        "marketData": {
            "bids": [
                {"px": {"value": "0.7900"}, "qty": "127"},
                {"px": {"value": "0.8100"}, "qty": "3"},
                {"px": {"value": "0.8000"}, "qty": "371"},
                {"px": {"value": "0.8100"}, "qty": "4"},
            ],
            "offers": [
                {"px": {"value": "0.8800"}, "qty": "790"},
                {"px": {"value": "0.8700"}, "qty": "200"},
                {"px": {"value": "0.8700"}, "qty": "102"},
            ],
        }
    }
    # Pass unwrapped bbo just as PmusClient.get_bbo returns
    bbo_unwrapped = NBA_BBO_RAW["marketData"]
    row = pc.build_row(
        NBA_MARKET, "nba", bbo_unwrapped, unsorted_dup_book,
        exchange_ts_ms=1766039845000, ingest_t=1766039845.25,
    )

    assert list(row.keys()) == EXPECTED_ROW_KEYS
    assert row["bid"] == 0.81
    assert row["bid_size"] == 7.0
    assert row["ask"] == 0.87
    assert row["ask_size"] == 302.0
    assert row["mid"] == pytest.approx(0.84)
    assert row["spread"] == pytest.approx(0.06)
    assert row["ob"]["bids"] == [
        [0.81, 3.0], [0.81, 4.0], [0.80, 371.0], [0.79, 127.0],
    ]
    assert row["ob"]["offers"] == [
        [0.87, 200.0], [0.87, 102.0], [0.88, 790.0],
    ]
    assert row["bid_levels"] == 4
    assert row["ask_levels"] == 3
    assert row["bid_shares_total"] == 34000.0
    assert row["ask_shares_total"] == 35000.0
    assert row["last"] == 0.80
    assert row["oi"] == 21.0
    assert row["state"] == "MARKET_STATE_OPEN"
    assert row["depth_unverified"] is False
    assert row["is_one_sided"] is False
    assert row["is_placeholder_cap"] is False
    assert json.dumps(row)


def test_one_sided_book_bids_only():
    book = {
        "marketData": {
            "bids": [{"px": {"value": "0.0100"}, "qty": "15"}],
            "offers": [],
        }
    }
    bbo = {"openInterest": "", "state": "MARKET_STATE_OPEN"}
    row = pc.build_row(
        NHL_ONE_SIDED_MARKET, "nhl", bbo, book,
        exchange_ts_ms=1766039845000, ingest_t=1766039845.5,
    )
    assert row["bid"] == 0.01
    assert row["bid_size"] == 15.0
    assert row["ask"] is None
    assert row["ask_size"] is None
    assert row["is_one_sided"] is True
    assert row["spread"] is None
    assert row["mid"] is None
    assert row["oi"] is None
    assert row["depth_unverified"] is True


def test_empty_book_and_unpriced_bbo():
    empty_book = {"marketData": {"bids": [], "offers": []}}
    unpriced_bbo = {"bidDepth": 0, "askDepth": 0, "state": "MARKET_STATE_OPEN"}
    row = pc.build_row(
        NBA_MARKET, "nba", unpriced_bbo, empty_book,
        exchange_ts_ms=1766039845000, ingest_t=1766039845.5,
    )
    assert row["bid"] is None
    assert row["ask"] is None
    assert row["bid_size"] is None
    assert row["ask_size"] is None
    assert row["depth_unverified"] is True
    assert row["is_one_sided"] is False
    assert row["is_placeholder_cap"] is False


def test_empty_book_falls_back_to_priced_bbo():
    empty_book = {"marketData": {"bids": [], "offers": []}}
    row = pc.build_row(
        NBA_MARKET, "nba", NBA_BBO_RAW, empty_book,
        exchange_ts_ms=1766039845000, ingest_t=1766039845.5,
    )
    assert row["bid"] == 0.81
    assert row["ask"] == 0.87
    assert row["bid_size"] is None
    assert row["ask_size"] is None
    assert row["bid_levels"] == 8
    assert row["ask_levels"] == 10
    assert row["depth_unverified"] is True


def test_placeholder_cap_detection():
    bid_cap_book = {"bids": [{"px": {"value": "0.999"}, "qty": "10"}], "offers": []}
    ask_cap_book = {"bids": [], "offers": [{"px": {"value": "0.001"}, "qty": "10"}]}

    r_bid_cap = pc.build_row(NBA_MARKET, "nba", {}, bid_cap_book, 1000, 1.0)
    r_ask_cap = pc.build_row(NBA_MARKET, "nba", {}, ask_cap_book, 1000, 1.0)
    r_normal = pc.build_row(NBA_MARKET, "nba", NBA_BBO_RAW, NBA_BOOK_RAW, 1000, 1.0)

    assert r_bid_cap["is_placeholder_cap"] is True
    assert r_ask_cap["is_placeholder_cap"] is True
    assert r_normal["is_placeholder_cap"] is False


def test_tick_and_min_qty_passthrough():
    row = pc.build_row(
        NBA_MARKET, "nba", NBA_BBO_RAW["marketData"], NBA_BOOK_RAW,
        exchange_ts_ms=1766039845000, ingest_t=1766039845.5,
    )
    assert row["tick_size"] == 0.005
    assert row["min_qty"] == 1.0


def test_timestamps_and_nanosecond_parsing():
    exchange_ms = 1766039845123
    ingest_t = 1766039845.25
    row = pc.build_row(
        NBA_MARKET, "nba", NBA_BBO_RAW, NBA_BOOK_RAW,
        exchange_ts_ms=exchange_ms, ingest_t=ingest_t,
    )
    expected_last_trade_ms = int(
        datetime(2026, 12, 18, 6, 37, 24, 774074, tzinfo=timezone.utc).timestamp() * 1000
    )
    assert row["quote_ts"] == exchange_ms
    assert row["exchange_ts"] == exchange_ms
    assert row["quote_ts_src"] == "http_date"
    assert row["exchange_ts_src"] == "http_date"
    assert row["ingest_ts"] == ingest_t
    assert row["recv_ts"] == ingest_t
    assert row["t"] == ingest_t
    assert row["last_trade_ts"] == expected_last_trade_ms
    assert pc.parse_iso_ms("not-a-timestamp") is None
    assert pc.parse_date_header_ms("Fri, 18 Dec 2026 06:37:25 GMT") == int(
        datetime(2026, 12, 18, 6, 37, 25, tzinfo=timezone.utc).timestamp() * 1000
    )


class _FakeTransport:
    """In-memory transport matching HeaderTransport / PmusClient interface."""

    def __init__(self, routes):
        self._routes = routes
        self.last_date_header = None
        self.date_headers = []
        self.calls = []

    def request(self, method, url, headers=None, params=None):
        self.calls.append((method, url, headers, params))
        assert (headers or {}).get("User-Agent") == pc.USER_AGENT
        assert url.startswith("https://gateway.polymarket.us")
        key = (url, tuple(sorted((params or {}).items())))
        val = self._routes.get(key, self._routes.get(url))
        if isinstance(val, Exception):
            raise val
        if callable(val):
            payload, date_hdr = val(method, url, headers, params)
        else:
            payload, date_hdr = val
        self.last_date_header = date_hdr
        self.date_headers.append(date_hdr)
        return payload


def test_run_pass_end_to_end(tmp_path):
    date_1 = "Fri, 18 Dec 2026 06:37:25 GMT"
    date_2 = "Fri, 18 Dec 2026 06:37:26 GMT"
    one_sided_book = {
        "marketData": {
            "bids": [{"px": {"value": "0.0100"}, "qty": "15"}],
            "offers": [],
        }
    }
    routes = {
        f"{pc.GATEWAY}/v1/markets/{NBA_MARKET['slug']}/bbo": (NBA_BBO_RAW, date_1),
        f"{pc.GATEWAY}/v1/markets/{NBA_MARKET['slug']}/book": (NBA_BOOK_RAW, date_1),
        f"{pc.GATEWAY}/v1/markets/{NHL_ONE_SIDED_MARKET['slug']}/bbo": (
            {"marketData": {"state": "MARKET_STATE_OPEN"}}, date_2
        ),
        f"{pc.GATEWAY}/v1/markets/{NHL_ONE_SIDED_MARKET['slug']}/book": (
            one_sided_book, None
        ),
        f"{pc.GATEWAY}/v1/markets/{NFL_RAISING_MARKET['slug']}/bbo": RuntimeError(
            "gateway 502"
        ),
    }
    transport = _FakeTransport(routes)
    client = pmus_client.PmusClient(transport=transport)

    tape_path = tmp_path / "tape.jsonl"
    meta_path = tmp_path / "meta.jsonl"
    logs = []
    markets = [
        (NBA_MARKET, "nba"),
        (NHL_ONE_SIDED_MARKET, "nhl"),
        (NFL_RAISING_MARKET, "nfl"),
    ]

    summary = pc.run_pass(
        client=client,
        transport=transport,
        tape_path=tape_path,
        meta_path=meta_path,
        pace_s=0.0,
        markets=markets,
        log=logs.append,
    )

    assert summary == {
        "discovered_in_scope": 3,
        "by_scope": {"nba": 1, "nhl": 1, "nfl": 1},
        "written": 2,
        "errors": 1,
        "two_sided": 1,
        "one_sided": 1,
        "empty": 0,
        "missing_tick": 0,
    }
    assert len(logs) == 1
    assert NFL_RAISING_MARKET["slug"] in logs[0]

    tape_rows = [json.loads(line) for line in tape_path.read_text().splitlines()]
    meta_rows = [json.loads(line) for line in meta_path.read_text().splitlines()]
    assert len(tape_rows) == 2
    assert len(meta_rows) == 2
    assert tape_rows[0]["slug"] == NBA_MARKET["slug"]
    assert tape_rows[0]["bid"] == 0.81
    assert tape_rows[1]["slug"] == NHL_ONE_SIDED_MARKET["slug"]
    assert tape_rows[1]["is_one_sided"] is True
    # Fallback to BBO Date header when book Date header is None
    assert tape_rows[1]["exchange_ts"] == pc.parse_date_header_ms(date_2)
    assert meta_rows[0]["tick"] == 0.005
    assert meta_rows[1]["tick"] == 0.01
    assert set(meta_rows[0].keys()) == {
        "t", "ts", "slug", "scope", "smt", "question", "game_start",
        "tick", "min_qty",
    }


def test_discover_in_scope_pagination_and_tick_backfill():
    page0_markets = [
        {
            "slug": f"aec-nba-lal-bos-2026-12-18-{i}",
            "marketType": "moneyline",
            "sportsMarketType": "basketball_team_full_game_winner",
        }
        for i in range(499)
    ]
    prop_missing_tick = {
        "slug": "astatc-nba-lal-bos-2026-12-18-pts-tatum-gte25",
        "marketType": "props",
        "sportsMarketType": "basketball_player_points",
        "question": "Jayson Tatum 25+ Points?",
        "gameStartTime": "2026-12-19T00:30:00Z",
    }
    page0_markets.append(prop_missing_tick)

    prop_with_tick = dict(NHL_ONE_SIDED_MARKET)
    excluded_sog = {
        "slug": "astatc-nhl-sea-pit-2026-12-18-sog-foo-gte3",
        "marketType": "props",
        "sportsMarketType": "hockey_player_shots_on_goal",
    }

    p0_params = tuple(sorted({
        "active": "true", "closed": "false", "categories": "sports",
        "limit": 500, "offset": 0,
    }.items()))
    p1_params = tuple(sorted({
        "active": "true", "closed": "false", "categories": "sports",
        "limit": 500, "offset": 500,
    }.items()))

    routes = {
        (f"{pc.GATEWAY}/v1/markets", p0_params): ({"markets": page0_markets}, None),
        (f"{pc.GATEWAY}/v1/markets", p1_params): (
            {"markets": [prop_with_tick, excluded_sog]}, None
        ),
        f"{pc.GATEWAY}/v1/market/slug/{prop_missing_tick['slug']}": (
            {"market": {
                **prop_missing_tick,
                "orderPriceMinTickSize": 0.005,
                "minimumTradeQty": 2,
            }},
            None,
        ),
    }
    transport = _FakeTransport(routes)
    discovered = pc.discover_in_scope(transport)

    assert len(discovered) == 2
    assert discovered[0][1] == "nba"
    assert discovered[0][0]["orderPriceMinTickSize"] == 0.005
    assert discovered[0][0]["minimumTradeQty"] == 2
    assert discovered[1][1] == "nhl"
    assert discovered[1][0]["slug"] == NHL_ONE_SIDED_MARKET["slug"]


def test_header_transport_records_date_headers(monkeypatch):
    class _FakeResp:
        headers = {"Date": "Fri, 18 Dec 2026 06:40:00 GMT"}

        def raise_for_status(self):
            return None

        def json(self):
            return {"ok": True}

    captured = {}

    def _fake_request(self, method, url, headers=None, params=None, timeout=None):
        captured["method"] = method
        captured["url"] = url
        captured["headers"] = headers
        captured["params"] = params
        captured["timeout"] = timeout
        return _FakeResp()

    monkeypatch.setattr(pc.requests.Session, "request", _fake_request)
    transport = pc.HeaderTransport()
    out = transport.request("GET", f"{pc.GATEWAY}/v1/markets", params={"limit": 1})

    assert out == {"ok": True}
    assert captured["headers"]["User-Agent"] == pc.USER_AGENT
    assert captured["timeout"] == 20
    assert transport.last_date_header == "Fri, 18 Dec 2026 06:40:00 GMT"
    assert transport.date_headers == ["Fri, 18 Dec 2026 06:40:00 GMT"]


def test_main_requires_once_and_handles_discovery_failure(monkeypatch, capsys, tmp_path):
    assert pc.main([]) == 2
    err = capsys.readouterr().err
    assert "--once" in err

    monkeypatch.setattr(pc, "DEFAULT_LOG_PATH", str(tmp_path / "prop.log"))
    monkeypatch.setattr(
        pc, "discover_in_scope",
        lambda _t: (_ for _ in ()).throw(RuntimeError("boom")),
    )
    assert pc.main(["--once"]) == 1
    assert "discovery failed" in capsys.readouterr().err
