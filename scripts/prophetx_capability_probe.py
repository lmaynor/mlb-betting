"""scripts/prophetx_capability_probe.py -- MAK-04 Phase 0 ProphetX capability probe.

Read-only capability probe of the existing ProphetX API access that answers four
binary/structural facts and writes JSON manifest + short evidence markdown.

Safety invariants:
- NEVER places, modifies, or cancels any order.
- NEVER calls any POST except POST /auth/login inside ProphetXClient.login().
- NEVER prints, logs, or writes any credential, token, access key, or secret key.
- Reuses custom.prophetx fetch() for Part A (no retry on failure) and the repo's
  ProphetXClient(environment='production-readonly') for Part B.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

CONNECTOR_BIN_DIR = Path.home() / "workspace" / "custom-connectors" / "custom.prophetx" / "bin"
DEFAULT_OUT_DIR = Path.home() / "workspace" / "beezy" / "prophetx-recorder-matcher" / "probe"

AFFILIATE_PATHS: tuple[str, ...] = (
    "/affiliate/get_tournaments",
    "/affiliate/get_sport_events?tournament_id=1",
    "/v3/affiliate/get_markets?event_id=1",
)

ENDPOINT_INVENTORY: tuple[str, ...] = (
    "GET /affiliate/get_tournaments (affiliate)",
    "GET /affiliate/get_sport_events (affiliate)",
    "GET /v3/affiliate/get_markets (affiliate)",
    "GET /mm/get_tournaments (trading)",
    "GET /mm/get_sport_events (trading)",
    "GET /v4/mm/get_markets (trading, includes market_strikes)",
    "GET /v4/mm/get_price_ladder (trading)",
    "GET /v4/mm/get_balance (trading, account)",
    "GET /v4/mm/get_order_history (trading, account)",
    "GET /v4/mm/get_order/{order_id} (trading, own order matched detail)",
    "GET /v4/mm/get_trades (trading, own account fills only -- NOT market-wide)",
)

FALLBACK_TOURNAMENTS: dict[str, int] = {
    "NBA": 132,
    "NHL": 234,
}

ACTIVE_EVENT_STATUSES = frozenset({
    "not_started",
    "pregame",
    "pre_game",
    "scheduled",
    "upcoming",
    "open",
    "active",
    "live",
    "in_play",
    "inplay",
    "in_progress",
    "started",
    "halftime",
    "1st",
    "2nd",
    "3rd",
    "4th",
})

TERMINAL_EVENT_STATUSES = frozenset({
    "closed",
    "ended",
    "finished",
    "complete",
    "completed",
    "settled",
    "cancelled",
    "canceled",
    "postponed",
    "abandoned",
    "void",
    "voided",
    "archived",
})

MAX_EVENTS_SAMPLED = 8
MAX_EXCERPT_CHARS = 1200

_TRADE_LIST_KEYS = frozenset({
    "trades",
    "trade_prints",
    "recent_trades",
    "market_trades",
    "executions",
    "fills",
    "last_trades",
    "prints",
    "tape",
    "matched_trades",
})

_LEVEL_TS_PRIORITY = (
    "updated_at",
    "update_time",
    "last_updated",
    "last_update",
    "exchange_ts",
    "exchange_timestamp",
    "source_updated_at",
    "quote_time",
    "book_ts",
    "modified_at",
    "timestamp",
    "ts",
    "created_at",
)

_LEVEL_TS_EXCLUDED = frozenset({
    "scheduled",
    "scheduled_utc",
    "start_time",
    "start_date",
    "commence_time",
    "settlement_time",
    "expires_at",
})

_SENSITIVE_KEY_RE = re.compile(
    r"(token|secret|access_key|api_key|password|authorization|credential)",
    re.IGNORECASE,
)

_BEARER_RE = re.compile(r"Bearer\s+[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _sanitize_text(text: str, secrets: tuple[str, ...] = ()) -> str:
    """Redact bearer tokens and any known secret strings before printing or writing."""
    out = _BEARER_RE.sub("Bearer [REDACTED]", str(text))
    for secret in secrets:
        if secret and len(secret) >= 4:
            out = out.replace(secret, "[REDACTED]")
    return out


def _redact_obj(obj: Any) -> Any:
    """Recursively redact values under sensitive-looking dictionary keys."""
    if isinstance(obj, dict):
        cleaned: dict[str, Any] = {}
        for k, v in obj.items():
            if _SENSITIVE_KEY_RE.search(str(k)):
                cleaned[str(k)] = "[REDACTED]"
            else:
                cleaned[str(k)] = _redact_obj(v)
        return cleaned
    if isinstance(obj, list):
        return [_redact_obj(item) for item in obj]
    return obj


def _parse_epoch_or_iso(raw: Any) -> tuple[str | None, str | None]:
    """Return (unit_label, parsed_utc_iso) for epoch s/ms/us/ns or ISO-8601 values."""
    if raw is None or isinstance(raw, bool):
        return None, None

    num: float | None = None
    if isinstance(raw, (int, float)):
        num = float(raw)
    elif isinstance(raw, str):
        stripped = raw.strip()
        if not stripped:
            return None, None
        if re.fullmatch(r"-?\d+(\.\d+)?", stripped):
            num = float(stripped)
        else:
            from mlb.execution.prophetx.books import parse_ts

            dt = parse_ts(stripped)
            if dt is not None:
                return "iso8601", dt.astimezone(timezone.utc).isoformat()
            return None, None

    if num is None:
        return None, None

    mag = abs(num)
    if mag >= 1e17:
        unit, seconds = "epoch_ns", num / 1e9
    elif mag >= 1e14:
        unit, seconds = "epoch_us", num / 1e6
    elif mag >= 1e11:
        unit, seconds = "epoch_ms", num / 1e3
    elif mag >= 1e8:
        unit, seconds = "epoch_s", num
    else:
        return None, None

    try:
        dt = datetime.fromtimestamp(seconds, tz=timezone.utc)
    except (OverflowError, OSError, ValueError):
        return None, None
    if not (2015 <= dt.year <= 2100):
        return None, None
    return unit, dt.isoformat()


def _iter_selection_groups(market: dict[str, Any]) -> list[tuple[str, int, list[dict[str, Any]]]]:
    """Collect (source_label, selection_idx, level_dicts) from a market payload."""
    groups: list[tuple[str, int, list[dict[str, Any]]]] = []

    def _collect(raw_selections: Any, label: str) -> None:
        if not isinstance(raw_selections, (list, tuple)):
            return
        for idx, sel in enumerate(raw_selections):
            if isinstance(sel, (list, tuple)):
                levels = [lv for lv in sel if isinstance(lv, dict)]
                if levels:
                    groups.append((label, idx, levels))
            elif isinstance(sel, dict):
                groups.append((label, idx, [sel]))

    _collect(market.get("selections"), "market.selections")
    strikes = market.get("market_strikes")
    if isinstance(strikes, (list, tuple)):
        for s_idx, strike in enumerate(strikes):
            if isinstance(strike, dict):
                _collect(strike.get("selections"), f"market_strikes[{s_idx}].selections")
    return groups


def _find_first_selection_excerpt(
    sampled_market_records: list[dict[str, Any]],
) -> tuple[str, str]:
    """Return (label, truncated_json_excerpt<=MAX_EXCERPT_CHARS) for one real market ladder."""
    for rec in sampled_market_records:
        event_id = rec["event_id"]
        for market in rec["markets"]:
            if not isinstance(market, dict):
                continue
            groups = _iter_selection_groups(market)
            if not groups:
                continue
            # Prefer a group with >= 2 levels so the excerpt is maximally informative.
            chosen = next((g for g in groups if len(g[2]) >= 2), groups[0])
            source_label, sel_idx, levels = chosen
            market_id = str(market.get("id") or market.get("market_id") or "")
            market_name = str(market.get("name") or "")
            snippet_obj = {
                "event_id": event_id,
                "market_id": market_id,
                "market_name": market_name,
                "source": f"{source_label}[{sel_idx}]",
                "n_levels": len(levels),
                "levels": _redact_obj(levels),
            }
            rendered = json.dumps(snippet_obj, indent=2, default=str)
            if len(rendered) > MAX_EXCERPT_CHARS:
                rendered = rendered[: MAX_EXCERPT_CHARS - 16].rstrip() + "\n... [truncated]"
            label = f"event_id={event_id} market_id={market_id} {source_label}[{sel_idx}]"
            return label, rendered
    return "none", "(no market selection ladder captured)"


def _run_part_a(secrets: tuple[str, ...]) -> tuple[dict[str, int | str], list[tuple[str, Any]]]:
    """Probe the affiliate Market Data API via custom.prophetx fetch() without retrying."""
    statuses: dict[str, int | str] = {}
    payloads: list[tuple[str, Any]] = []

    if str(CONNECTOR_BIN_DIR) not in sys.path:
        sys.path.insert(0, str(CONNECTOR_BIN_DIR))

    try:
        from prophetx_api import fetch  # type: ignore[import-not-found]
    except Exception as exc:  # noqa: BLE001
        err = f"IMPORT_ERROR:{type(exc).__name__}"
        for path in AFFILIATE_PATHS:
            statuses[path] = err
        return statuses, payloads

    for path in AFFILIATE_PATHS:
        try:
            result = fetch("production", path)
            if isinstance(result, tuple) and len(result) >= 2:
                status_code, payload = int(result[0]), result[1]
            else:
                status_code, payload = 0, result
            statuses[path] = status_code
            payloads.append((path, payload))
        except Exception as exc:  # noqa: BLE001
            detail = _sanitize_text(str(exc), secrets)
            statuses[path] = f"ERROR:{type(exc).__name__}"
            if detail:
                payloads.append((path, {"_error_type": type(exc).__name__}))
    return statuses, payloads


def _match_target_tournaments(tournaments: list[dict[str, Any]]) -> dict[str, int]:
    """Find NBA and NHL tournament IDs from /mm/get_tournaments, with repo fallback IDs."""
    found: dict[str, int] = {}
    for target in ("NBA", "NHL"):
        exact_id: int | None = None
        word_id: int | None = None
        pattern = re.compile(rf"\b{target}\b", re.IGNORECASE)
        for item in tournaments:
            if not isinstance(item, dict):
                continue
            tid_raw = item.get("id") if item.get("id") is not None else item.get("tournament_id")
            if tid_raw is None:
                continue
            try:
                tid = int(tid_raw)
            except (TypeError, ValueError):
                continue
            name = str(item.get("name") or item.get("display_name") or item.get("tournament_name") or "").strip()
            if name.upper() == target:
                exact_id = tid
                break
            if word_id is None and pattern.search(name):
                word_id = tid
        if exact_id is not None:
            found[target] = exact_id
        elif word_id is not None:
            found[target] = word_id
        else:
            found[target] = FALLBACK_TOURNAMENTS[target]
    return found


def _event_start_ts(event: dict[str, Any]) -> float | None:
    """Extract scheduled start epoch seconds from a ProphetX sport event dict."""
    for key in ("scheduled", "scheduled_utc", "start_time", "start_date", "commence_time"):
        raw = event.get(key)
        if raw is None:
            continue
        _unit, iso = _parse_epoch_or_iso(raw)
        if iso is not None:
            return datetime.fromisoformat(iso).timestamp()
    return None


def _select_events(
    events: list[dict[str, Any]],
    now_ts: float,
    limit: int = MAX_EVENTS_SAMPLED,
) -> list[dict[str, Any]]:
    """Select up to `limit` pregame/live events with nearest start times."""
    deduped: dict[str, dict[str, Any]] = {}
    for ev in events:
        if not isinstance(ev, dict):
            continue
        event_id = str(ev.get("event_id") or ev.get("id") or "").strip()
        if not event_id:
            continue
        status = str(ev.get("status") or ev.get("event_status") or "").strip().lower()
        if status in TERMINAL_EVENT_STATUSES:
            continue
        if event_id not in deduped:
            deduped[event_id] = ev

    def _rank(ev: dict[str, Any]) -> tuple[int, float, str]:
        event_id = str(ev.get("event_id") or ev.get("id") or "")
        status = str(ev.get("status") or ev.get("event_status") or "").strip().lower()
        is_explicit_active = 0 if status in ACTIVE_EVENT_STATUSES else 1
        start_ts = _event_start_ts(ev)
        dist = abs(start_ts - now_ts) if start_ts is not None else float("inf")
        return (is_explicit_active, dist, event_id)

    ranked = sorted(deduped.values(), key=_rank)
    return ranked[:limit]


def _compute_f1(
    affiliate_payloads: list[tuple[str, Any]],
    mm_payloads: list[tuple[str, Any]],
) -> dict[str, Any]:
    """F1 market_wide_trade_stream: true only if a probed endpoint returned market-wide trade prints."""
    hits: list[str] = []

    def _walk(obj: Any, source: str, path: str) -> None:
        if isinstance(obj, dict):
            for k, v in obj.items():
                key_l = str(k).lower()
                child_path = f"{path}.{k}" if path else str(k)
                if key_l in _TRADE_LIST_KEYS and isinstance(v, list) and v:
                    first = v[0]
                    if isinstance(first, dict):
                        fkeys = {str(fk).lower() for fk in first.keys()}
                        has_price = any(p in fkeys for p in ("price", "odds", "american_price"))
                        has_size = any(s in fkeys for s in ("quantity", "size", "amount", "stake", "volume"))
                        has_ts = any(t in fkeys for t in ("timestamp", "ts", "created_at", "updated_at", "time", "matched_at"))
                        if has_price and has_size and has_ts:
                            hits.append(f"{source}:{child_path}({len(v)})")
                _walk(v, source, child_path)
        elif isinstance(obj, list):
            for item in obj[:25]:
                _walk(item, source, f"{path}[]")

    for src, payload in affiliate_payloads + mm_payloads:
        _walk(payload, src, "")

    value = bool(hits)
    if value:
        evidence = (
            f"Market-wide trade-print fields found: {', '.join(hits[:5])}. "
            f"Inventory checked ({len(ENDPOINT_INVENTORY)} documented routes; account get_trades excluded)."
        )
    else:
        evidence = (
            f"No market-wide trade-print endpoint in documented inventory ({len(ENDPOINT_INVENTORY)} routes; "
            "own /v4/mm/get_trades excluded) and none appeared in probed affiliate/mm payloads."
        )
    return {"value": value, "evidence": evidence}


def _compute_f2(sampled_market_records: list[dict[str, Any]]) -> dict[str, Any]:
    """F2 depth_sizes: true if any selection carries numeric quantity at >= 2 price levels (L1 & L2)."""
    positive_examples: list[str] = []
    numeric_examples: list[str] = []
    markets_with_gt1_pos = 0
    markets_with_gt1_num = 0
    total_markets = 0

    for rec in sampled_market_records:
        for market in rec["markets"]:
            if not isinstance(market, dict):
                continue
            total_markets += 1
            market_id = str(market.get("id") or market.get("market_id") or "")
            market_name = str(market.get("name") or "")
            found_pos = False
            found_num = False
            for source_label, sel_idx, levels in _iter_selection_groups(market):
                by_price: dict[float, float] = {}
                for lv in levels:
                    price = lv.get("price")
                    qty = lv.get("quantity")
                    if isinstance(price, bool) or not isinstance(price, (int, float)):
                        continue
                    if isinstance(qty, bool) or not isinstance(qty, (int, float)):
                        continue
                    p_val = float(price)
                    q_val = float(qty)
                    by_price[p_val] = by_price.get(p_val, 0.0) + q_val

                ordered = sorted(by_price.items(), key=lambda item: item[0], reverse=True)
                pos_levels = [(p, q) for p, q in ordered if q > 0.0]

                if len(ordered) >= 2 and not found_num:
                    found_num = True
                    if len(numeric_examples) < 3:
                        (p1, q1), (p2, q2) = ordered[0], ordered[1]
                        numeric_examples.append(
                            f"{market_id}({market_name}) {source_label}[{sel_idx}]: "
                            f"L1={p1:g}@{q1:g}, L2={p2:g}@{q2:g} ({len(ordered)} lvls)"
                        )
                if len(pos_levels) >= 2 and not found_pos:
                    found_pos = True
                    if len(positive_examples) < 3:
                        (p1, q1), (p2, q2) = pos_levels[0], pos_levels[1]
                        positive_examples.append(
                            f"{market_id}({market_name}) {source_label}[{sel_idx}]: "
                            f"L1={p1:g}@{q1:g}, L2={p2:g}@{q2:g} ({len(pos_levels)} pos lvls)"
                        )
            if found_pos:
                markets_with_gt1_pos += 1
            if found_num:
                markets_with_gt1_num += 1

    examples = positive_examples if positive_examples else numeric_examples
    value = bool(markets_with_gt1_num > 0)
    if value:
        evidence = (
            f"{markets_with_gt1_pos}/{total_markets} markets have >1 level with quantity>0 "
            f"({markets_with_gt1_num}/{total_markets} with numeric quantity>=0). "
            f"Examples: {'; '.join(examples)}"
        )
    else:
        evidence = f"0/{total_markets} sampled markets had quantity at >=2 price levels."
    return {"value": value, "evidence": evidence}


def _compute_f3(sampled_market_records: list[dict[str, Any]]) -> dict[str, Any]:
    """F3 exchange_timestamps: true if selection/level dicts carry an exchange timestamp field."""
    observed_level_keys: set[str] = set()
    level_hit: tuple[str, Any, str, str] | None = None
    market_ts_hit: tuple[str, Any, str, str] | None = None

    def _check_dict_for_ts(d: dict[str, Any]) -> tuple[str, Any, str, str] | None:
        # Check prioritized known names first.
        for key in _LEVEL_TS_PRIORITY:
            if key in d and d[key] is not None:
                unit, iso = _parse_epoch_or_iso(d[key])
                if unit and iso:
                    return key, d[key], unit, iso
        # Fallback: inspect keys ending with timestamp-like suffixes.
        for key, raw in d.items():
            kl = str(key).lower()
            if kl in _LEVEL_TS_EXCLUDED or raw is None:
                continue
            if kl.endswith(("_at", "_ts", "_time", "_timestamp")):
                unit, iso = _parse_epoch_or_iso(raw)
                if unit and iso:
                    return str(key), raw, unit, iso
        return None

    for rec in sampled_market_records:
        for market in rec["markets"]:
            if not isinstance(market, dict):
                continue
            if market_ts_hit is None:
                market_ts_hit = _check_dict_for_ts(market)
            for _label, _sel_idx, levels in _iter_selection_groups(market):
                for lv in levels:
                    observed_level_keys.update(str(k) for k in lv.keys())
                    if level_hit is None:
                        level_hit = _check_dict_for_ts(lv)

    if level_hit is not None:
        field, raw_val, unit, iso_utc = level_hit
        return {
            "value": True,
            "evidence": (
                f"Selection/level field '{field}' present; raw={raw_val!r} "
                f"({unit} -> {iso_utc} UTC)."
            ),
        }

    keys_str = ", ".join(sorted(observed_level_keys)) if observed_level_keys else "none"
    note = f"No exchange timestamp on selection/level entries (keys seen: {keys_str})."
    if market_ts_hit is not None:
        m_field, m_raw, m_unit, m_iso = market_ts_hit
        note += f" Market-level '{m_field}' seen: raw={m_raw!r} ({m_unit} -> {m_iso} UTC)."
    return {"value": False, "evidence": note}


def _compute_f4(
    mm_payloads: list[tuple[str, Any]],
    sampled_market_records: list[dict[str, Any]],
) -> dict[str, Any]:
    """F4 raw_prices: detect adjusted_maker_price/adjusted_taker_price and raw American 'price'."""
    from mlb.execution.prophetx.books import american_to_prob

    adjusted_keys_found: set[str] = set()
    target_adjusted = {"adjusted_maker_price", "adjusted_taker_price"}

    def _walk(obj: Any) -> None:
        if isinstance(obj, dict):
            for k, v in obj.items():
                if str(k) in target_adjusted:
                    adjusted_keys_found.add(str(k))
                _walk(v)
        elif isinstance(obj, list):
            for item in obj:
                _walk(item)

    for _src, payload in mm_payloads:
        _walk(payload)

    raw_price_count = 0
    sample_raw_prices: list[Any] = []
    for rec in sampled_market_records:
        for market in rec["markets"]:
            if not isinstance(market, dict):
                continue
            for _label, _sel_idx, levels in _iter_selection_groups(market):
                for lv in levels:
                    p = lv.get("price")
                    if american_to_prob(p) is not None:
                        raw_price_count += 1
                        if len(sample_raw_prices) < 5:
                            sample_raw_prices.append(p)

    adjusted_present = bool(adjusted_keys_found)
    raw_present = raw_price_count > 0
    adj_desc = ", ".join(sorted(adjusted_keys_found)) if adjusted_present else "none"
    sample_desc = ", ".join(str(p) for p in sample_raw_prices) if sample_raw_prices else "none"
    return {
        "value": {
            "adjusted_fields_present": adjusted_present,
            "raw_ladder_prices_present": raw_present,
        },
        "evidence": (
            f"adjusted fields seen: {adj_desc}; "
            f"raw American 'price' levels: {raw_price_count} (samples: {sample_desc})."
        ),
    }


def _empty_facts(reason: str) -> dict[str, dict[str, Any]]:
    return {
        "F1_market_wide_trade_stream": {
            "value": False,
            "evidence": (
                f"{reason}; documented inventory ({len(ENDPOINT_INVENTORY)} routes; "
                "own /v4/mm/get_trades excluded) contains no market-wide trade endpoint."
            ),
        },
        "F2_depth_sizes": {"value": False, "evidence": f"{reason}; no /mm markets sampled."},
        "F3_exchange_timestamps": {"value": False, "evidence": f"{reason}; no /mm markets sampled."},
        "F4_raw_prices": {
            "value": {
                "adjusted_fields_present": False,
                "raw_ladder_prices_present": False,
            },
            "evidence": f"{reason}; no /mm payloads inspected.",
        },
    }


def _run_part_b(
    affiliate_payloads: list[tuple[str, Any]],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Probe the Trading API read route via ProphetXClient(environment='production-readonly')."""
    access_key = os.environ.get("PROPHETX_ACCESS_KEY") or ""
    secret_key = os.environ.get("PROPHETX_SECRET_KEY") or ""
    secrets = (access_key, secret_key)

    if not (access_key and secret_key):
        f1 = _compute_f1(affiliate_payloads, [])
        facts = _empty_facts("SKIPPED_NO_ENV")
        facts["F1_market_wide_trade_stream"] = f1
        return (
            {
                "status": "SKIPPED_NO_ENV",
                "login_ok": False,
                "events_sampled": [],
                "facts": facts,
            },
            [],
        )

    from mlb.execution.prophetx.client import ProphetXClient, _extract

    client = ProphetXClient(
        access_key=access_key,
        secret_key=secret_key,
        environment="production-readonly",
    )

    try:
        # Discard returned token immediately; never log or store it.
        client.login()
    except Exception as exc:  # noqa: BLE001
        err = f"LOGIN_FAILED:{type(exc).__name__}"
        _ = _sanitize_text(str(exc), secrets)
        f1 = _compute_f1(affiliate_payloads, [])
        facts = _empty_facts(err)
        facts["F1_market_wide_trade_stream"] = f1
        return (
            {
                "status": err,
                "login_ok": False,
                "events_sampled": [],
                "facts": facts,
            },
            [],
        )

    mm_payloads: list[tuple[str, Any]] = []
    sampled_market_records: list[dict[str, Any]] = []
    events_sampled: list[dict[str, Any]] = []

    try:
        tournaments_resp = client._get("/mm/get_tournaments")  # noqa: SLF001
        mm_payloads.append(("/mm/get_tournaments", tournaments_resp))
        tournaments = _extract(tournaments_resp, "tournaments")
    except Exception:  # noqa: BLE001
        tournaments = []

    target_tids = _match_target_tournaments(tournaments)
    all_events: list[dict[str, Any]] = []
    for _league, tid in target_tids.items():
        try:
            evs = client.get_sport_events(tid)
            mm_payloads.append((f"/mm/get_sport_events?tournament_id={tid}", evs))
            all_events.extend(evs)
        except Exception:  # noqa: BLE001
            continue

    chosen_events = _select_events(all_events, _utc_now().timestamp(), limit=MAX_EVENTS_SAMPLED)
    for ev in chosen_events:
        event_id = str(ev.get("event_id") or ev.get("id") or "")
        name = str(ev.get("name") or ev.get("event_name") or ev.get("display_name") or "")
        status = str(ev.get("status") or ev.get("event_status") or "")
        try:
            markets = client.get_markets(event_id)
        except Exception:  # noqa: BLE001
            events_sampled.append({
                "event_id": event_id,
                "name": name,
                "status": status,
                "n_markets": 0,
            })
            continue
        mm_payloads.append((f"/v4/mm/get_markets?event_id={event_id}", markets))
        sampled_market_records.append({"event_id": event_id, "markets": markets})
        events_sampled.append({
            "event_id": event_id,
            "name": name,
            "status": status,
            "n_markets": len(markets),
        })

    facts = {
        "F1_market_wide_trade_stream": _compute_f1(affiliate_payloads, mm_payloads),
        "F2_depth_sizes": _compute_f2(sampled_market_records),
        "F3_exchange_timestamps": _compute_f3(sampled_market_records),
        "F4_raw_prices": _compute_f4(mm_payloads, sampled_market_records),
    }
    return (
        {
            "status": "OK",
            "login_ok": True,
            "events_sampled": events_sampled,
            "facts": facts,
        },
        sampled_market_records,
    )


def _build_evidence_md(
    manifest: dict[str, Any],
    excerpt_label: str,
    excerpt_text: str,
) -> str:
    """Render concise, credential-free EVIDENCE.md."""
    facts = manifest["trading_route"]["facts"]
    affiliate_lines = [
        f"- `{path}`: `{status}`"
        for path, status in manifest["affiliate_route"].items()
    ]
    inventory_lines = [f"- `{entry}`" for entry in ENDPOINT_INVENTORY]

    f1 = facts["F1_market_wide_trade_stream"]
    f2 = facts["F2_depth_sizes"]
    f3 = facts["F3_exchange_timestamps"]
    f4 = facts["F4_raw_prices"]

    lines = [
        "# ProphetX Capability Probe Evidence (MAK-04 Phase 0)",
        "",
        f"- Probed at (UTC): `{manifest['probed_at_utc']}`",
        f"- Trading route status: `{manifest['trading_route']['status']}` "
        f"(login_ok=`{manifest['trading_route']['login_ok']}`, "
        f"events_sampled=`{len(manifest['trading_route']['events_sampled'])}`)",
        "",
        "## Affiliate Route HTTP Statuses",
        *affiliate_lines,
        "",
        "## Facts",
        f"- **F1 market_wide_trade_stream**: `{f1['value']}` — {f1['evidence']}",
        f"- **F2 depth_sizes**: `{f2['value']}` — {f2['evidence']}",
        f"- **F3 exchange_timestamps**: `{f3['value']}` — {f3['evidence']}",
        f"- **F4 raw_prices**: `{json.dumps(f4['value'])}` — {f4['evidence']}",
        "",
        "## Documented Endpoint Inventory",
        *inventory_lines,
        "",
        f"## Raw Selection Ladder Excerpt ({excerpt_label})",
        "```json",
        excerpt_text,
        "```",
        "",
    ]
    return "\n".join(lines)


def run_probe(out_dir: Path) -> dict[str, Any]:
    """Execute Part A + Part B probes and write capability_manifest.json and EVIDENCE.md."""
    probed_at = _utc_now().isoformat()
    secrets = (
        os.environ.get("PROPHETX_ACCESS_KEY") or "",
        os.environ.get("PROPHETX_SECRET_KEY") or "",
    )

    affiliate_statuses, affiliate_payloads = _run_part_a(secrets)
    trading_route, sampled_market_records = _run_part_b(affiliate_payloads)

    facts = trading_route["facts"]
    manifest: dict[str, Any] = {
        "probed_at_utc": probed_at,
        "affiliate_route": affiliate_statuses,
        "trading_route": trading_route,
        "gate_inputs": {
            "has_trade_stream": bool(facts["F1_market_wide_trade_stream"]["value"]),
            "has_depth": bool(facts["F2_depth_sizes"]["value"]),
        },
    }

    excerpt_label, excerpt_text = _find_first_selection_excerpt(sampled_market_records)
    evidence_md = _sanitize_text(
        _build_evidence_md(manifest, excerpt_label, excerpt_text),
        secrets,
    )

    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = out_dir / "capability_manifest.json"
    evidence_path = out_dir / "EVIDENCE.md"

    manifest_json = _sanitize_text(json.dumps(manifest, indent=2, default=str), secrets)
    manifest_path.write_text(manifest_json + "\n", encoding="utf-8")
    evidence_path.write_text(evidence_md, encoding="utf-8")
    return manifest


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only ProphetX capability probe for MAK-04 Phase 0.",
    )
    parser.add_argument(
        "--out",
        default=str(DEFAULT_OUT_DIR),
        help="Output directory for capability_manifest.json and EVIDENCE.md",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    out_dir = Path(args.out).expanduser()
    manifest = run_probe(out_dir)
    print(
        f"wrote {out_dir / 'capability_manifest.json'} and {out_dir / 'EVIDENCE.md'} "
        f"(trading_status={manifest['trading_route']['status']}, "
        f"events_sampled={len(manifest['trading_route']['events_sampled'])}, "
        f"has_trade_stream={manifest['gate_inputs']['has_trade_stream']}, "
        f"has_depth={manifest['gate_inputs']['has_depth']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
