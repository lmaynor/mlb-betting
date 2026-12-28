#!/usr/bin/env python3
"""Build the RES-52 forward open frame from the BestBook opener bank.

Frame construction v1 (Dec 7, 2026; any change is a pre-registration
amendment under RES-52-MODERATE-DOG-FORWARD-PREREG-2026-12-07.md and
rows before/after must be reported separately):

  Population: every game in bestbook_openers.jsonl (earliest BestBook
  quotes, banked by extract_bestbook_closes.py from 2026-12-07 on).

  Print selection, per game and market (spread, total): a book's print
  is its earliest side="yes" row plus its earliest side="no" row for
  the market's defining key (spread: the team whose line defines the
  contract, yes = that team covers, no = the other team covers;
  total: yes = over, no = under). Among books with both rows, the
  frame takes the book whose print's earlier row is earliest; ties
  break on book name. Book, both timestamps, and both lines are
  recorded per game so the basis stays auditable. If the yes/no lines
  differ (the two sides were first seen at different lines),
  pair_line_match is False and the row is still emitted, flagged.

  Schedule join: BestBook events join to the ESPN schedule
  (cbb/data/games.parquet) on event date + normalized team names
  (mapping's full names vs the schedule's home/away names; BestBook
  abbreviations vs schedule abbreviations as a fallback). Unmatched
  games are listed in the coverage report by name, never dropped
  silently.

  Projection join: MOD-06 walk-forward predictions
  (cbb/model/predictions/preds_<season>.parquet) by ESPN game_id.
  pred_margin / pred_total are null where no banked projection
  exists; the coverage report counts them. As of Dec 7, 2026 the
  banked 2026-27 projections end Nov 28, 2026, so forward rows carry
  no projection until the data layer is refreshed and the walk-
  forward is run forward (see the RES-52 build report).

  Finals: margin/total from the schedule's scores once completed.

Output: forward_open_frame.parquet + forward_open_frame_coverage.json
beside this script. Rebuilt from the bank on each run (the bank is
the permanent record; the frame is a view).

Usage:
  build_forward_open_frame.py [--openers PATH] [--out PATH]
"""
import json, os, re, sys
from datetime import datetime, timezone

import pandas as pd

HOME = os.path.expanduser("~")
BENCH = os.path.join(HOME, "workspace/beezy/cbb/benchmark")
OPENERS = os.path.join(BENCH, "bestbook_openers.jsonl")
GAMES = os.path.join(HOME, "workspace/beezy/cbb/data/games.parquet")
PREDS_DIR = os.path.join(HOME, "workspace/beezy/cbb/model/predictions")
OUT = os.path.join(BENCH, "forward_open_frame.parquet")
COVERAGE = os.path.join(BENCH, "forward_open_frame_coverage.json")


def norm_name(s):
    if not s:
        return ""
    s = s.lower().replace("&", "and")
    s = re.sub(r"[^a-z0-9 ]", "", s)
    return re.sub(r"\s+", " ", s).strip()


def load_schedule():
    g = pd.read_parquet(GAMES)
    g = g[g["season"] == 2027].copy()
    g["date_str"] = g["game_date"].astype(str)
    g["hn"] = g["home_name"].map(norm_name)
    g["an"] = g["away_name"].map(norm_name)
    return g


def match_game(sched, date_str, away_name, home_name, away_ab, home_ab):
    day = sched[sched["date_str"] == date_str]
    if len(day) == 0:
        return None
    an, hn = norm_name(away_name), norm_name(home_name)
    hit = day[(day["an"] == an) & (day["hn"] == hn)]
    if len(hit) == 1:
        return hit.iloc[0]
    if away_ab and home_ab:
        hit = day[(day["away_abbrev"].str.upper() == away_ab.upper())
                  & (day["home_abbrev"].str.upper() == home_ab.upper())]
        if len(hit) == 1:
            return hit.iloc[0]
    return None


def load_preds():
    preds = {}
    for season in (2027,):
        p = os.path.join(PREDS_DIR, f"preds_{season}.parquet")
        if os.path.exists(p):
            df = pd.read_parquet(p)
            for r in df.itertuples():
                preds[int(r.game_id)] = (float(r.margin_mean), float(r.total_mean))
    return preds


def choose_prints(rows):
    """rows: opener-bank rows for one event+market. Yield per-book prints."""
    by_book = {}
    for r in rows:
        by_book.setdefault(r["book"], {})[r["side"]] = r
    prints = []
    for book, sides in by_book.items():
        if "yes" in sides and "no" in sides:
            y, n = sides["yes"], sides["no"]
            prints.append({
                "book": book, "yes": y, "no": n,
                "t_open": min(y.get("t") or 0, n.get("t") or 0),
            })
    prints.sort(key=lambda p: (p["t_open"], p["book"]))
    return prints


def main():
    args = sys.argv[1:]
    openers_path = args[args.index("--openers") + 1] if "--openers" in args else OPENERS
    out_path = args[args.index("--out") + 1] if "--out" in args else OUT

    bank = []
    if os.path.exists(openers_path):
        with open(openers_path) as f:
            bank = [json.loads(l) for l in f if l.strip()]
    sched = load_schedule()
    preds = load_preds()

    from collections import defaultdict
    by_event_market = defaultdict(list)
    for r in bank:
        by_event_market[(r["event"], r["market"])].append(r)

    frame, unmatched, no_print = [], [], []
    for (event, market), rows in sorted(by_event_market.items()):
        head = rows[0]
        prints = choose_prints(rows)
        if not prints:
            no_print.append(event)
            continue
        p = prints[0]
        y, n = p["yes"], p["no"]
        tip = head.get("tip_utc")
        tip_ts = None
        if tip:
            tip_ts = datetime.fromisoformat(tip.replace("Z", "+00:00")).timestamp()
        t_open = p["t_open"]
        game = match_game(sched, head.get("event_date"), head.get("away"),
                          head.get("home"), head.get("away_id"), head.get("home_id"))
        game_id = None
        margin = total = None
        if game is None:
            unmatched.append({"event": event, "away": head.get("away"),
                              "home": head.get("home"), "date": head.get("event_date")})
        else:
            game_id = int(game["game_id"])
            if bool(game["completed"]):
                margin = int(game["home_score"]) - int(game["away_score"])
                total = int(game["home_score"]) + int(game["away_score"])
        pred_margin, pred_total = preds.get(game_id, (None, None)) if game_id else (None, None)
        frame.append({
            "game_id": game_id,
            "bb_event": event,
            "event_date": head.get("event_date"),
            "away": head.get("away"), "home": head.get("home"),
            "market": market,
            "book": p["book"],
            "defining_team": y.get("team"),
            "line_yes": y.get("line"), "price_yes": y.get("american"),
            "line_no": n.get("line"), "price_no": n.get("american"),
            "pair_line_match": (y.get("line") == n.get("line")),
            "t_open_utc": datetime.fromtimestamp(t_open, tz=timezone.utc).isoformat(),
            "scheduled_utc": tip,
            "hrs_before_tip": ((tip_ts - t_open) / 3600.0) if tip_ts else None,
            "pred_margin": pred_margin, "pred_total": pred_total,
            "margin": margin, "total": total,
        })

    df = pd.DataFrame(frame)
    df.to_parquet(out_path, index=False)
    coverage = {
        "built_utc": datetime.now(timezone.utc).isoformat(),
        "openers_path": openers_path,
        "bank_rows": len(bank),
        "frame_rows": len(df),
        "frame_games": int(df["bb_event"].nunique()) if len(df) else 0,
        "rows_with_projection": int(df["pred_margin"].notna().sum()) if len(df) else 0,
        "rows_matched_to_schedule": int(df["game_id"].notna().sum()) if len(df) else 0,
        "pair_line_mismatch_rows": int((~df["pair_line_match"]).sum()) if len(df) else 0,
        "unmatched_events": unmatched,
        "events_without_complete_print": sorted(set(no_print)),
    }
    cov_path = os.path.join(os.path.dirname(out_path),
                            "forward_open_frame_coverage.json")
    with open(cov_path, "w") as f:
        json.dump(coverage, f, indent=1)
    print(f"frame: {coverage['frame_rows']} row(s), {coverage['frame_games']} game(s), "
          f"{coverage['rows_with_projection']} with projection, "
          f"{len(unmatched)} unmatched, {len(set(no_print))} without a complete print")
    print(f"wrote {out_path} and {cov_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
