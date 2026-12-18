"""scripts/prophetx_panel_dryrun.py -- Lane B dry run (Dec 11, 2026).

ZERO venue contact of any kind: no ProphetX client is constructed, no
order path is touched. Inputs are local files only:
  - BestBook board cache (px book rows + panel prices)
  - bestbook_mapping_<date>.json (event start times)
Fairs come from the production panel-fair service via
mlb.execution.prophetx.panel_fairs (leave-ProphetX-out panel fairs).

Two evaluation passes over ONE slate (events dated --event-date):
  A) production quoter config, untouched (window T-4h..T-15m);
  B) dry-run snapshot pass: identical except window_open_min widened
     to --window-open-min (default 1800 = 30h) so a snapshot taken the
     night before the slate can be priced end to end. This deviation
     is dry-run only and is printed in the summary.

Caps (both passes, conservative defaults = quoter defaults):
  base quote $5, per-quote cap $10, aggregate cap $50, balance
  assumption $200, offset 1.0c, spread floor 1.5c, min touch $25,
  snapshot max age 240s, maker fee coefficient published 0.01.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import replace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mlb.execution.prophetx.books import american_to_prob  # noqa: E402
from mlb.execution.prophetx.fees import fee_per_stake  # noqa: E402
from mlb.execution.prophetx.panel_fairs import (  # noqa: E402
    BestBookPanelFairProvider,
    export_fairs_snapshot,
    load_mapping_starts,
    parse_iso_epoch,
    views_from_bestbook_cache,
)
from mlb.execution.prophetx.quoter import ProphetXQuoterConfig, evaluate_market  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", default=os.path.expanduser("~/workspace/beezy/bestbook-eval/bestbook_state_cache.json"))
    ap.add_argument("--mapping", default=os.path.expanduser("~/workspace/beezy/bestbook-eval/bestbook_mapping_2026-12-12.json"))
    ap.add_argument("--event-date", default="2026-12-12")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--window-open-min", type=float, default=1800.0)
    ap.add_argument("--balance", type=float, default=200.0)
    args = ap.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    with open(args.cache, "r", encoding="utf-8") as fh:
        cache = json.load(fh)
    now = parse_iso_epoch(cache.get("built_utc"))
    lines = cache.get("lines") or {}
    starts = load_mapping_starts(args.mapping)

    provider = BestBookPanelFairProvider()
    seeded = provider.seed_from_cache_lines(lines, recv_t=now)
    for ev, ts in starts.items():
        provider.set_start(ev, ts)

    views, vstats = views_from_bestbook_cache(lines, starts=starts, now=now, event_date=args.event_date)
    views.sort(key=lambda v: (v.scheduled_ts or 0, v.event_id, v.market_name))

    base_cfg = ProphetXQuoterConfig()
    passes = {
        "A_production_window": base_cfg,
        "B_dryrun_window30h": replace(base_cfg, window_open_min=args.window_open_min),
    }

    report: dict = {
        "cache_built_utc": cache.get("built_utc"),
        "now_epoch": now,
        "seeded_panel_lines": seeded,
        "view_stats": vstats,
        "views_considered": len(views),
        "caps": {
            "base_quote_usd": base_cfg.base_quote_usd,
            "per_quote_cap_usd": base_cfg.per_quote_cap_usd,
            "aggregate_cap_usd": base_cfg.aggregate_cap_usd,
            "balance_assumption_usd": args.balance,
            "quote_offset_prob": base_cfg.quote_offset,
            "min_book_spread": base_cfg.min_book_spread,
            "min_touch_qty_usd": base_cfg.min_touch_qty,
            "fee_side": base_cfg.fee_side,
            "fee_coef": "published maker 0.01",
        },
        "passes": {},
    }

    snapshot = export_fairs_snapshot(provider, views)
    with open(os.path.join(args.out_dir, "fairs_snapshot.json"), "w", encoding="utf-8") as fh:
        json.dump(snapshot, fh, indent=1, sort_keys=True)
    report["fairs_snapshot_entries"] = len(snapshot)

    for name, cfg in passes.items():
        committed = 0.0
        skips: dict[str, int] = {}
        quotes = []
        fair_valid = 0
        spread_floor_pass = 0
        for view in views:
            detail = provider.fair_detail(view)
            if detail.get("valid"):
                fair_valid += 1
            if view.spread >= cfg.min_book_spread:
                spread_floor_pass += 1
            fair = provider.fair_prob0(view)
            ev = evaluate_market(
                view, fair, cfg=cfg, balance=args.balance,
                committed=committed, net_inventory_usd=0.0, now=now,
            )
            committed = ev.committed_after
            if ev.outcome != "QUOTED":
                skips[ev.reason] = skips.get(ev.reason, 0) + 1
                continue
            sides = []
            for s in ev.sides:
                fair_side = fair if s.outcome_index == 0 else 1.0 - fair
                implied = american_to_prob(s.american_price)
                sides.append({
                    "outcome": s.outcome_name,
                    "american_price": s.american_price,
                    "stake_usd": s.stake_usd,
                    "target_prob": round(s.target_prob, 5),
                    "fair_prob": round(fair_side, 5),
                    "fee_adj_edge_prob": round(fair_side - implied, 5) if implied else None,
                    "maker_fee_per_stake": round(fee_per_stake(fair_side), 6),
                    "px_touch_usd": view.outcomes[s.outcome_index].touch_qty,
                    "px_best_prob": view.outcomes[s.outcome_index].best_prob,
                })
            quotes.append({
                "event_id": view.event_id,
                "market": view.market_name,
                "line": view.line,
                "bb_line_id": view.market_id,
                "mins_to_start": round(view.mins_to_start, 1) if view.mins_to_start is not None else None,
                "px_spread_prob": round(view.spread, 5),
                "panel_fair_prob0": round(fair, 5),
                "panel_books_used": [b["book"] for b in detail.get("books_used") or []],
                "panel_dispersion_c": detail.get("dispersion_c"),
                "sides": sides,
            })
        report["passes"][name] = {
            "quoted_markets": len(quotes),
            "quoted_sides": sum(len(q["sides"]) for q in quotes),
            "committed_usd": round(committed, 2),
            "skips": dict(sorted(skips.items())),
            "views_with_valid_panel_fair": fair_valid,
            "views_clearing_spread_floor_on_px_book": spread_floor_pass,
            "quotes": quotes,
        }

    # Pass C (diagnostic): panel prob from the same devigged Tier1/2 books,
    # ignoring ONLY the 30s freshness gate (books may be hours old on their
    # `since` clocks for next-day lines). Still requires >=3 quoting books
    # and dispersion <= 3.0c. Shows the would-be quotes the wiring produces
    # end to end; production semantics remain Passes A/B.
    pf = provider._pf
    committed = 0.0
    skips_c: dict[str, int] = {}
    quotes_c = []
    diag_rows = []
    for view in views:
        books = provider.service.devigged_books(view.market_id, "prophetx", now, "pregame")
        usable = [b for b in books.values() if b.get("prob") is not None]
        row = {"event_id": view.event_id, "market": view.market_name, "line": view.line,
               "tier_books_quoting": sorted(b["book"] for b in usable),
               "ages_s": {b["book"]: (round(b["age_s"], 1) if b.get("age_s") is not None else None) for b in usable}}
        fair_c = None
        if len(usable) >= 3:
            probs = [b["prob"] for b in usable]
            if (max(probs) - min(probs)) * 100.0 <= 3.0:
                fair_c = pf.weighted_median([(b["prob"], b["weight"]) for b in usable])
        row["panel_prob_relaxed_freshness"] = round(fair_c, 5) if fair_c is not None else None
        diag_rows.append(row)
        ev = evaluate_market(view, fair_c, cfg=passes["B_dryrun_window30h"], balance=args.balance,
                             committed=committed, net_inventory_usd=0.0, now=now)
        committed = ev.committed_after
        if ev.outcome != "QUOTED":
            skips_c[ev.reason] = skips_c.get(ev.reason, 0) + 1
            continue
        sides = []
        for s in ev.sides:
            fair_side = fair_c if s.outcome_index == 0 else 1.0 - fair_c
            implied = american_to_prob(s.american_price)
            sides.append({
                "outcome": s.outcome_name,
                "american_price": s.american_price,
                "stake_usd": s.stake_usd,
                "target_prob": round(s.target_prob, 5),
                "fair_prob": round(fair_side, 5),
                "fee_adj_edge_prob": round(fair_side - implied, 5) if implied else None,
                "maker_fee_per_stake": round(fee_per_stake(fair_side), 6),
                "px_touch_usd": view.outcomes[s.outcome_index].touch_qty,
                "px_best_prob": view.outcomes[s.outcome_index].best_prob,
            })
        quotes_c.append({
            "event_id": view.event_id, "market": view.market_name, "line": view.line,
            "bb_line_id": view.market_id,
            "mins_to_start": round(view.mins_to_start, 1) if view.mins_to_start is not None else None,
            "px_spread_prob": round(view.spread, 5),
            "panel_fair_prob0": round(fair_c, 5),
            "panel_books_used": sorted(b["book"] for b in usable),
            "sides": sides,
        })
    report["passes"]["C_diagnostic_relaxed_freshness"] = {
        "quoted_markets": len(quotes_c),
        "quoted_sides": sum(len(q["sides"]) for q in quotes_c),
        "committed_usd": round(committed, 2),
        "skips": dict(sorted(skips_c.items())),
        "quotes": quotes_c,
        "diagnostics": diag_rows,
    }

    with open(os.path.join(args.out_dir, "dryrun_summary.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=1)
    print(json.dumps({k: (v if not isinstance(v, dict) else {kk: (vv if kk != "quotes" else f"<{len(vv)} quotes>") for kk, vv in v.items()}) for k, v in report.items() if k != "passes"}, indent=1))
    for name, p in report["passes"].items():
        print(name, "quoted:", p["quoted_markets"], "sides:", p["quoted_sides"], "committed:", p["committed_usd"], "skips:", p["skips"],
              "valid_fairs:", p.get("views_with_valid_panel_fair"), "spread_floor_pass:", p.get("views_clearing_spread_floor_on_px_book"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
