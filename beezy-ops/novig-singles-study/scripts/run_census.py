#!/usr/bin/env python3
"""Work item 1 — CENSUS of Novig singles per in-scope system (Nov 28, 2026).

Same table shape as the Kalshi census: markets / events / two-sided % / median
spread / volume, plus Novig-specific fields the brief requires: strikes vs
sportsbook lines (banked for the conversion audit), depth at touch, the >=5c
spread-capacity share stated explicitly, per-market fee object and voids field.

Also computes the N1 preliminary synchronized executable edge snapshot: at census
time, sharp fair (ex-Novig, ProphetX-preferred) repriced to each Novig strike vs
Novig's live executable ask, both sides, taker EV net of (a) the fee as actually
charged pregame (WHEN_LIVE -> 0) and (b) a stress fee at the full coefficient.

Outputs:
  outputs/census_2026-11-28.json          (aggregates + edge snapshot)
  outputs/census_markets_2026-11-28.jsonl (one row per in-scope market)
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, "/home/hatch/workspace/beezy/novig-singles-study/scripts")
import common as cm

OUT = cm.OUT_DIR
OUT.mkdir(parents=True, exist_ok=True)


def agg(vals) -> dict:
    v = [x for x in vals if x is not None and np.isfinite(x)]
    if not v:
        return {"n": 0, "median": None, "p25": None, "p75": None, "mean": None}
    a = np.array(v, dtype=float)
    return {"n": int(len(a)), "median": round(float(np.median(a)), 4),
            "p25": round(float(np.percentile(a, 25)), 4),
            "p75": round(float(np.percentile(a, 75)), 4),
            "mean": round(float(np.mean(a)), 4)}


def census_system(client, system_id: str, cfg: dict, now_ts: float) -> tuple[dict, list[dict]]:
    mkts = client.list_markets(cfg["league"], marketType=cfg["mtype"])
    rows = []
    for m in mkts:
        if m.get("status") != "OPEN":
            continue
        t = cm.touch_from_market(m)
        fee = m.get("fee") or {}
        try:
            strike = float(m.get("strike")) if m.get("strike") is not None else None
        except (TypeError, ValueError):
            strike = None
        starts = (m.get("startsTs") or 0) / 1000.0
        rows.append({
            "system": system_id, "league": cfg["league"], "mtype": cfg["mtype"], "stat": cfg["stat"],
            "market_id": m["marketId"], "event_id": m.get("eventId"),
            "description": m.get("description"),
            "player": cm.parse_player(m.get("description", ""), m.get("strike"), cfg["mtype"]),
            "strike": strike,
            "starts_ts": starts,
            "mins_to_start": round((starts - now_ts) / 60.0, 1),
            "volume": m.get("volume") or 0, "open_interest": m.get("openInterest") or 0,
            "voids": m.get("voids"),
            "fee_coefficient": fee.get("coefficient"), "fee_maker_credit": fee.get("makerCredit"),
            "fee_charged": fee.get("charged"),
            **t,
        })
    two = [r for r in rows if r["two_sided"]]
    spr = [r["spread"] for r in two if r["spread"] is not None]
    wide = [s for s in spr if s >= 0.0499]
    pre24 = [r for r in rows if 0 <= r["mins_to_start"] <= 1440]
    summary = {
        "system": system_id, "league": cfg["league"], "mtype": cfg["mtype"],
        "markets": len(rows),
        "events": len({r["event_id"] for r in rows}),
        "two_sided_pct": round(100.0 * len(two) / len(rows), 1) if rows else None,
        "spread": agg(spr),
        "spread_ge5c_share_of_two_sided_pct": round(100.0 * len(wide) / len(spr), 1) if spr else None,
        "spread_ge5c_share_of_all_pct": round(100.0 * len(wide) / len(rows), 1) if rows else None,
        "bid_qty_over_touch": agg([r["bid_qty_over"] for r in two]),
        "bid_qty_under_touch": agg([r["bid_qty_under"] for r in two]),
        "volume_total": int(sum(r["volume"] for r in rows)),
        "open_interest_total": int(sum(r["open_interest"] for r in rows)),
        "markets_starting_next_24h": len(pre24),
        "strikes_per_player_median": None,
        "voids_values": sorted({r["voids"] for r in rows}),
        "fee_tuples": sorted({(r["fee_coefficient"], r["fee_maker_credit"], r["fee_charged"]) for r in rows}),
    }
    if rows:
        from collections import Counter
        cnt = Counter(r["player"] for r in rows)
        summary["strikes_per_player_median"] = float(np.median(list(cnt.values())))
    return summary, rows


def census_protected(client, league: str, mtypes: list[str]) -> dict:
    rows = []
    for mt in mtypes:
        for m in client.list_markets(league, marketType=mt):
            if m.get("status") != "OPEN":
                continue
            t = cm.touch_from_market(m)
            rows.append({"mtype": mt, **t, "volume": m.get("volume") or 0})
    two = [r for r in rows if r["two_sided"]]
    spr = [r["spread"] for r in two if r["spread"] is not None]
    return {
        "league": league, "markets": len(rows),
        "events": None,
        "two_sided_pct": round(100.0 * len(two) / len(rows), 1) if rows else None,
        "spread": agg(spr),
        "spread_ge5c_share_of_two_sided_pct": round(100.0 * len([s for s in spr if s >= 0.0499]) / len(spr), 1) if spr else None,
        "volume_total": int(sum(r["volume"] for r in rows)),
    }


def edge_snapshot(rows: list[dict], sharp: dict) -> dict:
    """N1 preliminary: synchronized executable take EV vs sharp fair at the Novig strike."""
    per_system: dict[str, list[dict]] = {}
    for r in rows:
        if not r["two_sided"] or r["strike"] is None or r["mins_to_start"] is None or r["mins_to_start"] < 5:
            continue
        cfg = cm.SYSTEMS[r["system"]]
        sh = sharp.get((cfg["bp_sport"], cfg["stat"], cm.norm_name(r["player"])))
        if not sh:
            continue
        ln, p0 = sh["main_line"], sh["p_fair"]
        if abs(r["strike"] - ln) > (5.1 if cfg["stat"] in ("points", "pra") else 2.1):
            continue
        fair = cm.reprice_prob(ln, p0, r["strike"], cfg["stat"])
        coef = float(r["fee_coefficient"] or 0.06)
        ev_over_free = (fair - r["best_ask_over"]) * 100.0
        ev_under_free = ((1.0 - fair) - r["best_ask_under"]) * 100.0
        ev_over_stress = ev_over_free - cm.taker_fee_c(coef, r["best_ask_over"])
        ev_under_stress = ev_under_free - cm.taker_fee_c(coef, r["best_ask_under"])
        per_system.setdefault(r["system"], []).append({
            "best_ev_free_c": max(ev_over_free, ev_under_free),
            "best_ev_stress_c": max(ev_over_stress, ev_under_stress),
            "exact_strike": abs(r["strike"] - ln) < 0.1,
            "mid_minus_fair_c": ((r["best_bid_over"] + r["best_ask_over"]) / 2.0 - fair) * 100.0,
        })
    out = {}
    for sysid, lst in per_system.items():
        bf = np.array([x["best_ev_free_c"] for x in lst])
        bs = np.array([x["best_ev_stress_c"] for x in lst])
        out[sysid] = {
            "n_matched": len(lst),
            "n_exact_strike": int(sum(x["exact_strike"] for x in lst)),
            "mean_best_take_ev_fee_as_charged_c": round(float(bf.mean()), 3),
            "median_best_take_ev_fee_as_charged_c": round(float(np.median(bf)), 3),
            "share_best_ev_ge_0p5c_fee_as_charged_pct": round(100.0 * float((bf >= 0.5).mean()), 1),
            "share_best_ev_ge_0p5c_stress_fee_pct": round(100.0 * float((bs >= 0.5).mean()), 1),
            "mean_best_take_ev_stress_c": round(float(bs.mean()), 3),
            "mid_minus_fair_mean_c_descriptive_only": round(float(np.mean([x["mid_minus_fair_c"] for x in lst])), 3),
        }
    return out


def main():
    client = cm.make_client()
    now = datetime.now(timezone.utc)
    now_ts = now.timestamp()
    summaries, all_rows = {}, []
    for sysid, cfg in cm.SYSTEMS.items():
        s, rows = census_system(client, sysid, cfg, now_ts)
        summaries[sysid] = s
        all_rows.extend(rows)
        print(f"{sysid}: {s['markets']} mkts, {s['two_sided_pct']}% two-sided, "
              f"med spread {s['spread']['median']}, >=5c share {s['spread_ge5c_share_of_two_sided_pct']}%", flush=True)

    protected = {}
    for league, mts in cm.PROTECTED_TYPES.items():
        protected[league] = census_protected(client, league, mts)
        print(f"protected {league}: {protected[league]['markets']} mkts", flush=True)

    # Depth-beyond-touch sample: full book (depth 10) for up to 15 two-sided markets/system
    depth_sample = {}
    for sysid, cfg in cm.SYSTEMS.items():
        cand = [r for r in all_rows if r["system"] == sysid and r["two_sided"]][:15]
        depths = []
        for r in cand:
            try:
                b = client.get_book(r["market_id"], depth=10)
            except Exception:
                continue
            for side, oid, touch in (("over", r["over_outcome_id"], r["best_bid_over"]),
                                     ("under", r["under_outcome_id"], r["best_bid_under"])):
                lv = b.bids.get(oid) or []
                if touch is not None and lv:
                    depths.append(sum(q for p, q in lv if float(p) >= touch - 0.03))
            time.sleep(0.05)
        if depths:
            depth_sample[sysid] = agg(depths)
    print("depth sample done", flush=True)

    # Sharp snapshot for the N1 edge read (today + tomorrow ET dates for NFL Sunday)
    from zoneinfo import ZoneInfo
    et = ZoneInfo("America/New_York")
    sharp = {}
    for d in [now.astimezone(et).date().isoformat(),
              (now.astimezone(et).date()).isoformat()]:
        sharp.update(cm.fetch_sharp_snapshot(d))
    # tomorrow's slate too (NFL Sunday + next NBA/NHL day)
    from datetime import timedelta
    sharp.update(cm.fetch_sharp_snapshot((now.astimezone(et).date() + timedelta(days=1)).isoformat()))
    edge = edge_snapshot(all_rows, sharp)
    print("edge snapshot done", flush=True)

    census = {
        "generated_utc": now.isoformat(),
        "note": "Novig public catalog (/v3/public/*), read-only, declared UA. Spreads in probability units (0.05 = 5c).",
        "systems": summaries,
        "protected_twins_census_only": protected,
        "depth_within_3c_of_touch_sample": depth_sample,
        "n1_edge_snapshot": edge,
        "sharp_players_matched": len(sharp),
    }
    (OUT / "census_2026-11-28.json").write_text(json.dumps(census, indent=2))
    with open(OUT / "census_markets_2026-11-28.jsonl", "w", encoding="utf-8") as f:
        for r in all_rows:
            f.write(json.dumps(r, sort_keys=True) + "\n")
    print(json.dumps({"markets_total": len(all_rows), "edge_systems": list(edge)}, indent=2))


if __name__ == "__main__":
    main()
