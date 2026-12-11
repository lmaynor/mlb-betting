"""scorecard -- MAK-01 offset ladder checkpoint report (Dec 4 checkpoint / kill-bar reads).

Loads the ladder bank (Novig/offset_ladder) and prints, per rung, the dual-track
scorecard from ev.maker_settlement (Block A markout / Block B cash reality, never
merged), plus progress against the preregistration's judging sample
(160 settled fills per rung over >= 14 game-days) and any active halts.

Usage: python scorecard.py [--bucket BUCKET]
"""

from __future__ import annotations

import argparse
import os
import sys
from collections import defaultdict
from statistics import mean, median

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.environ.get("LADDER_MAK03_ROOT", os.path.expanduser("~/workspace/mlb-betting-mak03")))

import ladder  # noqa: E402
import ladder_bank as lb  # noqa: E402
from ev import maker_settlement  # noqa: E402

SETTLED = (maker_settlement.STATUS_WIN, maker_settlement.STATUS_LOSS, maker_settlement.STATUS_VOID)


def _p90(vals: list[float]) -> float:
    s = sorted(vals)
    return s[min(len(s) - 1, int(0.9 * len(s)))]


def _fmt_stats(vals: list[float]) -> str:
    if not vals:
        return "n=0"
    return f"n={len(vals)} median={median(vals):.1f} p90={_p90(vals):.1f}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bucket", default=None)
    args = ap.parse_args(argv)
    from ev.novig import shadow_bank as sb
    store = sb.make_store("gcs", args.bucket)
    states = lb.load_quote_states(store)
    settlements = lb.load_settlements(store)
    control = lb.load_control(store)
    runs = lb.load_run_summaries(store)

    print(f"quote states: {len(states)} | settlement records: {len(settlements)} | polls banked: {len(runs)}")
    halts = {k: v for k, v in control.items() if k.startswith("halt:")}
    if halts:
        print("ACTIVE HALTS:")
        for k, v in sorted(halts.items()):
            print(f"  {k}: {v.get('reason')} (set {v.get('set_at')})")
    else:
        print("no active halts")

    by_rung_states: dict[str, list[dict]] = defaultdict(list)
    for st in states.values():
        by_rung_states[st.get("rung") or "?"].append(st)
    by_rung_recs: dict[str, list[dict]] = defaultdict(list)
    for rec in settlements.values():
        st = states.get(rec.get("order_id") or "", {})
        by_rung_recs[rec.get("rung_id") or st.get("rung") or "?"].append(rec)

    for rung in ("rung_1c", "rung_2c", "rung_3c", "control"):
        sts = by_rung_states.get(rung, [])
        recs = by_rung_recs.get(rung, [])
        filled = [s for s in sts if (s.get("fill_qty_units") or 0) > 0]
        settled_fills = [r for r in recs if r.get("settlement_status") in SETTLED]
        game_days = sorted({s.get("game_day") for s in filled if s.get("game_day")})
        resting = sum(1 for s in sts if s.get("terminal_status") in ("RESTING", "PARTIAL"))
        print("\n" + "=" * 72)
        print(f"RUNG {rung}: quotes={len(sts)} resting={resting} filled_orders={len(filled)} "
              f"settled_fills={len(settled_fills)}/{ladder.FILLS_PER_RUNG_TARGET} "
              f"game_days={len(game_days)}/{ladder.MIN_GAME_DAYS}")
        unfilled = [s for s in sts if (s.get("fill_qty_units") or 0) <= 0 and s.get("p_cons_close") is not None]
        print(maker_settlement.scorecard(recs, unfilled_quotes=unfilled))

    # ---- RUL-20261129 Q4 disclosures (Dec 4 checkpoint) --------------------------
    print("\n" + "=" * 72)
    print("DISCLOSURES (RUL-20261129): realized vs nominal offset; snapshot ages; "
          "control repost drops")
    all_states = list(states.values())
    for rung in ("rung_1c", "rung_2c", "rung_3c", "control"):
        sts = [s for s in all_states if (s.get("rung") or "?") == rung]
        with_off = [s for s in sts if s.get("realized_offset_c") is not None
                    and s.get("offset_c") is not None]
        if with_off:
            nom = mean(float(s["offset_c"]) for s in with_off)
            real = mean(float(s["realized_offset_c"]) for s in with_off)
            print(f"\n{rung}: offset over {len(with_off)} quotes: nominal mean {nom:+.2f}c, "
                  f"realized mean {real:+.2f}c (realized - nominal {real - nom:+.2f}c)")
            by_stratum: dict[str, list[dict]] = defaultdict(list)
            for s in with_off:
                by_stratum[str(s.get("stratum"))].append(s)
            for stratum in sorted(by_stratum):
                ss = by_stratum[stratum]
                print(f"  stratum {stratum}: n={len(ss)} nominal mean "
                      f"{mean(float(s['offset_c']) for s in ss):+.2f}c, realized mean "
                      f"{mean(float(s['realized_offset_c']) for s in ss):+.2f}c")
        else:
            print(f"\n{rung}: no quotes with realized-offset instrumentation yet")
        ages_post = [float(s["snapshot_age_sec_at_post"]) for s in sts
                     if s.get("snapshot_age_sec_at_post") is not None]
        ages_fill = [float(s["snapshot_age_sec_at_fill"]) for s in sts
                     if s.get("snapshot_age_sec_at_fill") is not None]
        print(f"  snapshot age at creation (s): {_fmt_stats(ages_post)}")
        print(f"  snapshot age at fill (s):     {_fmt_stats(ages_fill)}")
    drops = sum(int(r.get("control_repost_dropped_300s") or 0) for r in runs)
    print(f"\ncontrol repost evaluations dropped (300s window closed): {drops} "
          f"across {len(runs)} banked polls")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
