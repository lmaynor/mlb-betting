"""MLB earned runs, BettingPros panel: inventory + grade with the RES-09
discovery screen's own machinery (scripts/discovery_screen.py imported
unmodified), reusing the Nov 19 revival's outcome adapter verbatim (same
sports-leader pitching logs, same join conventions).

The only new code is the panel source: the banked BettingPros historical
backfill CSVs (Odds/bettingpros/earned_runs/*.csv, market_id 290 in
mlb_core.odds.bettingpros.MARKETS), reshaped from wide (one row per
player x line, one column pair per book) into the screen's long frame shape.

Book identity: the screen's gate counts AN book_ids in REAL_BOOKS
{68, 69, 75, 79, 123, 71, 49}. The five members verified in banked AN panels
(68 draftkings, 69 fanduel, 75 betmgm, 79 bet365, 123 caesars -- see
scripts/distribution_pop_screen.py BOOKS) are mapped to the same sportsbook's
BP column. Every other BP book column gets an id outside REAL_BOOKS, exactly
as AN's consensus/open series are excluded there. ESPNBet is the pre-rebrand
theScore Bet column (mlb_core.odds.bettingpros: ESPNBet rebranded to
theScore Bet, id 33); the two columns are merged into one book for depth.
"""
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.expanduser("~/workspace/mlb-betting-fixes/scripts"))
sys.path.insert(0, os.path.expanduser("~/workspace/beezy/er-revival-work/work"))
import discovery_screen as DS  # noqa: E402
from run_er_screen import build_er_adapter  # noqa: E402  (revival adapter, verbatim)

WORK = os.path.expanduser("~/workspace/beezy/er-bp-work")
DATA = os.path.join(WORK, "data")
OUT = os.path.join(WORK, "outputs")
os.makedirs(OUT, exist_ok=True)

BOOK_COLS = ["bet365", "DraftKings", "BetMGM", "FanDuel", "theScore Bet",
             "BetRivers", "SugarHouse", "PartyCasino", "Fliff", "Caesars",
             "PointsBet", "Hard Rock Bet", "ESPNBet", "Fanatics"]
# BP column -> AN book_id for the screen's verified real books.
GATE_BOOK_IDS = {"DraftKings": 68, "FanDuel": 69, "BetMGM": 75,
                 "bet365": 79, "Caesars": 123}
# Every other book gets a distinct id outside REAL_BOOKS (never counted).
OTHER_BOOK_IDS = {}
_n = 900
for _b in BOOK_COLS:
    if _b not in GATE_BOOK_IDS:
        OTHER_BOOK_IDS[_b] = _n
        _n += 1
BOOK_IDS = {**GATE_BOOK_IDS, **OTHER_BOOK_IDS}


def load_bp_csvs() -> pd.DataFrame:
    frames = []
    for f in sorted(glob.glob(os.path.join(DATA, "*.csv"))):
        d = pd.read_csv(f, dtype=str)
        d["__file_date"] = os.path.basename(f).replace(".csv", "")
        frames.append(d)
    return pd.concat(frames, ignore_index=True)


def book_odds(row, book):
    """(over, under) odds strings for a book column; theScore Bet falls back
    to the legacy ESPNBet column when its own is empty (same book, id 33)."""
    o = row.get(f"{book}_Over")
    u = row.get(f"{book}_Under")
    if book == "theScore Bet" and (pd.isna(o) or str(o).strip() == ""):
        o = row.get("ESPNBet_Over")
        u = row.get("ESPNBet_Under")
    return o, u


def two_sided(row, book) -> bool:
    o, u = book_odds(row, book)
    return all(isinstance(x, str) and x.strip() not in ("", "nan") for x in (o, u))


def inventory(raw: pd.DataFrame) -> dict:
    inv = {}
    inv["csv_files"] = int(raw["__file_date"].nunique())
    inv["total_rows"] = int(len(raw))
    inv["date_min"] = str(raw["Date"].min())
    inv["date_max"] = str(raw["Date"].max())
    inv["file_date_matches_date_col"] = bool(
        (raw["__file_date"] == raw["Date"]).all())
    pg = raw.drop_duplicates(["Date", "Player"])
    inv["pitcher_games"] = int(len(pg))
    inv["pitcher_games_by_season"] = (
        pg.groupby(pg["Date"].str.slice(0, 4)).size().to_dict())
    rows_per_pg = raw.groupby(["Date", "Player"]).size()
    inv["rows_per_pitcher_game"] = {
        str(k): int(v) for k, v in rows_per_pg.value_counts().sort_index().items()}
    # per-book two-sided population over player x line rows (ESPNBet merged)
    pop = {}
    for b in BOOK_COLS:
        if b == "ESPNBet":
            continue
        pop[b] = int(raw.apply(lambda r: two_sided(r, b), axis=1).sum())
    inv["book_two_sided_rows"] = pop
    inv["espnbet_legacy_column_rows"] = int(
        raw.apply(lambda r: two_sided(r, "ESPNBet"), axis=1).sum())
    depth_books = [b for b in BOOK_COLS if b != "ESPNBet"]
    raw = raw.copy()
    raw["depth_all"] = raw.apply(
        lambda r: sum(1 for b in depth_books if two_sided(r, b)), axis=1)
    raw["depth_gate5"] = raw.apply(
        lambda r: sum(1 for b in GATE_BOOK_IDS if two_sided(r, b)), axis=1)
    inv["depth_all_books_per_player_line_row"] = {
        str(k): int(v) for k, v in raw["depth_all"].value_counts().sort_index().items()}
    inv["depth_gate5_per_player_line_row"] = {
        str(k): int(v) for k, v in raw["depth_gate5"].value_counts().sort_index().items()}
    per_pg = raw.groupby(["Date", "Player"])[["depth_all", "depth_gate5"]].max()
    inv["depth_all_books_per_pitcher_game_max"] = {
        str(k): int(v) for k, v in per_pg["depth_all"].value_counts().sort_index().items()}
    inv["depth_gate5_per_pitcher_game_max"] = {
        str(k): int(v) for k, v in per_pg["depth_gate5"].value_counts().sort_index().items()}
    inv["lines"] = {str(k): int(v) for k, v in
                    raw["Line"].value_counts().sort_index().items()}
    return inv


def build_frames(raw: pd.DataFrame) -> list[pd.DataFrame]:
    rows = []
    for _, r in raw.iterrows():
        try:
            line = float(r["Line"])
        except (TypeError, ValueError):
            continue
        matchup = str(r["Matchup"])
        if " at " in matchup:
            away, home = [x.strip() for x in matchup.split(" at ", 1)]
        elif " @ " in matchup:
            away, home = [x.strip() for x in matchup.split(" @ ", 1)]
        else:
            continue
        base = {"date": str(r["Date"]),
                "event_id": f"{r['Date']}|{away}@{home}",
                "player_name": r["Player"], "team_abbr": r["Team"],
                "home_abbr": home, "away_abbr": away,
                "market": "earned_runs", "is_milestone": False, "line": line}
        for book in BOOK_COLS:
            if book == "ESPNBet":
                continue
            o, u = book_odds(r, book)
            for side, odds in (("over", o), ("under", u)):
                if isinstance(odds, str) and odds.strip() not in ("", "nan"):
                    try:
                        ov = float(odds.replace("+", "").replace("−", "-"))
                    except ValueError:
                        continue
                    rows.append({**base, "book_id": BOOK_IDS[book],
                                 "side": side, "odds": ov})
    return [pd.DataFrame(rows)]


def season_of(dates: pd.Series) -> pd.Series:
    return dates.str.slice(0, 4)


def run_gate(frames, adapter, min_books, full=False):
    panel, counts = DS.build_panel(frames, min_books=min_books,
                                   date_mode=DS.DATE_MODE["mlb"])
    settled, scounts = DS.settle(panel, adapter["actuals"], "earned_runs",
                                 game_map=adapter["game_map"],
                                 alias=adapter["alias"])
    s = settled[settled["y"].notna()].copy()
    run = {"min_books": min_books, "panel_counts": counts,
           "panel_rows": int(len(panel)), "settle_counts": scounts,
           "settled_rows": int(len(s)),
           "settled_by_season": (s.groupby(season_of(s["date"])).size().to_dict()
                                 if len(s) else {}),
           "panel_by_season": (panel.groupby(season_of(panel["date"])).size().to_dict()
                               if len(panel) else {})}
    if full:
        if len(s):
            feat = DS.trailing_features(adapter["actuals"], "earned_runs", s,
                                        adapter["ambiguous"])
            oos = DS.walk_forward(feat)
        else:
            # Zero-row panel: the screen's trailing_features cannot run on an
            # empty frame; score_cell/verdict handle the empty OOS directly
            # and return the insufficient_data floor verdict themselves.
            oos = s.iloc[0:0]
        m = DS.score_cell(oos)
        run["n_oos_pre_floor"] = int(len(oos))
        run["metrics"] = {k: (None if isinstance(vv, float) and not np.isfinite(vv)
                              else vv) for k, vv in m.items()}
        v, reasons = DS.verdict(m)
        run["verdict"] = v
        run["verdict_reasons"] = reasons
        if len(s):
            run["line_distribution"] = s["line"].value_counts().sort_index().to_dict()
            run["over_rate"] = float(s["y"].mean())
            run["mean_actual_er"] = float(s["actual"].mean())
        return run, panel, s, oos
    return run, panel, s, None


def main() -> int:
    raw = load_bp_csvs()
    inv = inventory(raw)
    frames = build_frames(raw)
    long_rows = int(len(frames[0])) if frames else 0
    inv["long_frame_rows"] = long_rows
    print(json.dumps(inv, indent=1, default=str), flush=True)

    adapter = build_er_adapter()
    result = {"inventory": inv, "runs": {}}
    diag = {}

    # min_books=1: authoritative panel depth distribution + settle baseline
    run1, panel1, s1, _ = run_gate(frames, adapter, 1)
    result["runs"]["min_books_1"] = run1
    diag["n_books_distribution"] = {
        str(k): int(v) for k, v in
        panel1["n_books"].value_counts().sort_index().items()} if len(panel1) else {}
    diag["books_in_bank"] = ("gate-mapped: DK 68, FanDuel 69, BetMGM 75, "
                             "bet365 79, Caesars 123; other BP books present "
                             "but outside the screen's REAL_BOOKS")
    diag["min_books_1"] = {
        "panel_rows": run1["panel_rows"], "settled": run1["settled_rows"],
        "settle_counts": run1["settle_counts"],
        "settled_dates": int(s1["date"].nunique()) if len(s1) else 0,
        "over_rate": float(s1["y"].mean()) if len(s1) else None,
        "mean_actual_er": float(s1["actual"].mean()) if len(s1) else None,
        "line_distribution": (s1["line"].value_counts().sort_index().to_dict()
                              if len(s1) else {})}

    # date-convention falsification: settle the same panel with dates shifted
    # +/- 1 day; the true convention must dominate (revival's proof method).
    shift_rates = {}
    for shift in (-1, 1):
        sh = frames[0].copy()
        sh["date"] = (pd.to_datetime(sh["date"]) +
                      pd.Timedelta(days=shift)).dt.strftime("%Y-%m-%d")
        psh, _ = DS.build_panel([sh], min_books=1, date_mode="slate")
        ssh, csh = DS.settle(psh, adapter["actuals"], "earned_runs",
                             game_map=adapter["game_map"], alias=adapter["alias"])
        shift_rates[f"shift_{shift:+d}d"] = {
            "panel_rows": int(len(psh)), "settled": int(csh["settled"]),
            "settle_rate": (csh["settled"] / len(psh)) if len(psh) else None}
    diag["date_shift_falsification"] = shift_rates
    diag["settle_rate_unshifted"] = (
        run1["settle_counts"]["settled"] / run1["panel_rows"]
        if run1["panel_rows"] else None)

    # registered gate
    run4, panel4, s4, oos4 = run_gate(frames, adapter, 4, full=True)
    result["runs"]["min_books_4"] = run4
    if len(s4):
        s4.to_parquet(os.path.join(OUT, "bp_er_settled_panel.parquet"))
    if oos4 is not None and len(oos4):
        oos4.to_parquet(os.path.join(OUT, "bp_er_oos.parquet"))
    print(f"min_books=4: panel={len(panel4)} settled={len(s4)} "
          f"verdict={run4.get('verdict')}", flush=True)

    # below-gate diagnostics at 3 and 2 books (labeled diagnostics, not verdicts)
    for mb in (3, 2):
        runx, panelx, sx, oosx = run_gate(frames, adapter, mb, full=True)
        diag[f"min_books_{mb}"] = {
            "panel_rows": runx["panel_rows"], "settled": runx["settled_rows"],
            "settle_counts": runx["settle_counts"],
            "diagnostic_metrics": runx.get("metrics"),
            "diagnostic_verdict_if_it_were_the_gate": runx.get("verdict")}
        print(f"min_books={mb} (diagnostic): panel={len(panelx)} "
              f"settled={len(sx)} n_oos={runx.get('n_oos_pre_floor')}", flush=True)

    with open(os.path.join(OUT, "bp_er_screen_result.json"), "w") as fh:
        json.dump(result, fh, indent=1, default=str)
    with open(os.path.join(OUT, "bp_er_diagnostics.json"), "w") as fh:
        json.dump(diag, fh, indent=1, default=str)
    print("verdict:", run4.get("verdict"), run4.get("verdict_reasons"))
    print(json.dumps(run4.get("metrics", {}), indent=1, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
