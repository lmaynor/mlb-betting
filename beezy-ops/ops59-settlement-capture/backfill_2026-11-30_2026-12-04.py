#!/usr/bin/env python3
"""OPS-59 two-pass backfill driver, Nov 30 - Dec 4, 2026 slates.

Pass 1 (banked data only): Nov 30 NBA from the sportsleader game-logs
parquet (the only on-disk source holding Nov 30, BOSDAL included); NHL
goals through Dec 3 from the skater master; Dec 1 imported from the
rebounds-shadow-arms race bank exactly as banked (spec: import, do not
re-resolve).

Pass 2 (after the GCS box-score refresh): Dec 3 / Dec 4 NBA from the
refreshed master; Dec 4 NHL attempted (the skater master ends Dec 3, so
those rows bank UNRESOLVED/SOURCE_STALE rather than being papered
over).

Writes settlement-bank/BACKFILL-2026-12-04.md with per-date coverage
before any recovery is claimed.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
from pathlib import Path

BANK = Path("/home/hatch/workspace/beezy/settlement-bank")
BEEZY = Path("/home/hatch/workspace/beezy")
DESK = BEEZY / "live-sniper-signals/nba/props_taker_desk"
RACE = BEEZY / "rebounds-shadow-arms/race_bank/2026-12-01"

_spec = importlib.util.spec_from_file_location(
    "resolve_settlements", BANK / "resolve_settlements.py")
rs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rs)


def seed_dec1() -> dict:
    """Import the Dec 1 race bank into the settlement bank's schema.

    Two graded populations, exactly as the shard hunt built them:
    A1 = verification_audit VERIFIED rows for 2026-12-01, first-wins by
    (ticker, side), ask = candidate.ask_side, fee = 0.07*ask*(1-ask);
    A2 = Challenger_B1 fires, first-wins by (ticker, side),
    ask = ask_side, fee = fee_per_contract or the same formula.
    Outcomes come from outcomes_day.jsonl as banked; nothing is
    re-resolved.
    """
    outcomes = {}
    with open(RACE / "outcomes_day.jsonl") as f:
        for line in f:
            d = json.loads(line)
            outcomes[d["ticker"]] = d["actual_rebounds"]
    existing = rs.latest_states(rs.load_bank_date("2026-12-01"))
    new_rows = []

    def add(fire_like: dict, pop_tag: str):
        key = (fire_like["ticker"], fire_like["side"], pop_tag)
        if key in existing:
            return
        fire = dict(fire_like, pop_tag=pop_tag)
        if fire_like["ticker"] in outcomes:
            res = rs.resolved(fire, float(outcomes[fire_like["ticker"]]),
                              "race_bank_2026-12-01",
                              "seed import from rebounds-shadow-arms "
                              "race bank; not re-resolved (spec)")
        else:
            res = rs.unresolved(fire, "PLAYER_NOT_IN_GAME",
                                "race_bank_2026-12-01",
                                "seed import: ticker has no outcome "
                                "row in the race bank")
        row = rs.make_bank_row(fire, "2026-12-01", res)
        new_rows.append(row)
        existing[key] = row

    seen: dict[tuple[str, str], dict] = {}
    with open(DESK / "verification_audit.jsonl") as f:
        for line in f:
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            if d.get("outcome") != "VERIFIED" \
                    or d.get("date") != "2026-12-01":
                continue
            seen.setdefault((d["ticker"], d["side"]), d)
    for (ticker, side), d in seen.items():
        ask = d["candidate"]["ask_side"]
        add({"ticker": ticker, "family": "KXNBAREB",
             "game": d.get("game"), "player": d.get("player"),
             "player_id": None, "strike": d.get("strike"), "side": side,
             "decision_ts": d.get("ts_iso"),
             "verified_ask": ask,
             "fee_per_contract": 0.07 * ask * (1 - ask),
             "stat_name": "rebounds"}, "verification_audit_verified")

    fires: dict[tuple[str, str], dict] = {}
    with open(RACE / "score/Challenger_B1_fires.jsonl") as f:
        for line in f:
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            fires.setdefault((d["ticker"], d["side"]), d)
    for (ticker, side), d in fires.items():
        ask = d["ask_side"]
        add({"ticker": ticker, "family": "KXNBAREB",
             "game": d.get("game"), "player": d.get("player"),
             "player_id": None, "strike": d.get("strike"), "side": side,
             "decision_ts": d.get("ts"),
             "verified_ask": ask,
             "fee_per_contract": d.get("fee_per_contract")
             or 0.07 * ask * (1 - ask),
             "stat_name": "rebounds"}, "challenger_b1_fires")

    rs.append_bank_rows("2026-12-01", new_rows)
    return {"seed_rows_appended": len(new_rows)}


def coverage_lines() -> list[str]:
    lines = []
    for date in ("2026-11-30", "2026-12-01", "2026-12-02",
                 "2026-12-03", "2026-12-04"):
        latest = rs.latest_states(rs.load_bank_date(date))
        if not latest:
            lines.append(f"| {date} | (none) | 0 | 0 | 0 | no fires "
                         f"banked |")
            continue
        by_family: dict[str, list[dict]] = {}
        for r in latest.values():
            by_family.setdefault(r["family"], []).append(r)
        for fam, rows in sorted(by_family.items()):
            res = [r for r in rows if r["outcome"] in rs.RESOLVED_STATES]
            unr = [r for r in rows if r["outcome"] == "UNRESOLVED"]
            srcs = sorted({r["resolver_source"] for r in rows})
            reasons = sorted({f"{r['unresolved_reason']} x"
                              f"{sum(1 for u in unr if u['unresolved_reason'] == r['unresolved_reason'])}"
                              for r in unr})
            lines.append(
                f"| {date} | {fam} | {len(rows)} | {len(res)} | "
                f"{len(unr)} | {', '.join(srcs)}"
                + (f"; unresolved: {', '.join(reasons)}" if reasons
                   else "") + " |")
    return lines


def main() -> int:
    summary: dict[str, object] = {}
    summary["seed_dec1"] = seed_dec1()

    logs = rs.Sportsleader()
    skaters = rs.SkaterMaster()
    summary["pass1_2026-11-30"] = rs.resolve_date(
        "2026-11-30", families=("desk", "family", "nhl"),
        sources=("sportsleader", "nhl"), logs=logs, skaters=skaters)
    summary["pass1_2026-12-02"] = rs.resolve_date(
        "2026-12-02", families=("nhl",), sources=("nhl",),
        skaters=skaters)
    summary["pass1_2026-12-03"] = rs.resolve_date(
        "2026-12-03", families=("nhl",), sources=("nhl",),
        skaters=skaters)

    subprocess.run(["bash", str(rs.REFRESH_SH)], check=True,
                   capture_output=True, text=True)
    master = rs.NbaMaster()
    summary["pass2_2026-12-03"] = rs.resolve_date(
        "2026-12-03", families=("desk", "family"), sources=("master",),
        master=master)
    summary["pass2_2026-12-04"] = rs.resolve_date(
        "2026-12-04", families=("desk", "family", "nhl"),
        sources=("master", "nhl"), master=master, skaters=skaters)
    summary["index_rows"] = rs.rebuild_index()

    report = [
        "# OPS-59 backfill coverage — Nov 30 to Dec 4, 2026 slates",
        "",
        "Two passes, reported separately as the spec requires. Pass 1 "
        "used only data already banked on this VM; pass 2 ran after "
        "the GCS box-score refresh "
        "(novig-offset-ladder/refresh_boxscores.sh). A fire is "
        "accounted for when its bank row is resolved (WIN / LOSS / "
        "PUSH_VOID) or UNRESOLVED with a named reason; nothing below "
        "is imputed.",
        "",
        "| Date | Family | Fires | Resolved | Unresolved | Sources / "
        "reasons |",
        "|---|---|---|---|---|---|",
        *coverage_lines(),
        "",
        "## Notes",
        "",
        "- Nov 30 NBA resolves from the sportsleader game-logs "
        "parquet, the file the shard hunt's inventory missed; its 7 "
        "games include BOSDAL, which the ladder cache never held.",
        "- Dec 1 is the race-bank seed import (A1 verification-audit "
        "population and A2 Challenger B1 population), not a "
        "re-resolution.",
        "- Dec 3 / Dec 4 NBA resolve from the refreshed GCS master; "
        "the needed games (WASMIA, CLECHI, UTAHPOR, PHIATL) are banked "
        "on provider date slate+1 under the measured date convention.",
        "- Dec 4 NHL goals fires stay UNRESOLVED/SOURCE_STALE: the "
        "skater master ends 2026-12-03. They resolve on the first "
        "nightly run after the master refresh passes Dec 4; they are "
        "pending, not lost.",
        "- Did-not-play rows are UNRESOLVED/DID_NOT_PLAY_UNVERIFIED "
        "by the build's DNP decision (see the OPS-59 build report): "
        "Kalshi settles a withdrawn player's markets at an "
        "exchange-set fair price, so no box-score-derived settlement "
        "exists to bank.",
    ]
    (BANK / "BACKFILL-2026-12-04.md").write_text("\n".join(report) + "\n")
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
