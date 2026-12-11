"""MLB earned runs: FORMAL re-run under the Nov 19, 2026 standards amendment
redefining the discovery screen's real-book gate set (Luc: "Redefine which
books count for the gate, then re-run formally").

The amendment (written to disk BEFORE this run, in
beezy/mlb-earned-runs-revival-2026-11-19.md and on the RES-15 registry row):
for a given market, the gate set is the independent real US books that
actually post that market on the panel being screened; skins of one operator
count once; a book posting zero rows for the market across the panel's full
history is not a member for that market. Membership only -- the >=4-book
gate, the RES-09 floors, the pass elements, and the classification logic are
untouched, and scripts/discovery_screen.py is imported UNMODIFIED, exactly
as in the revival and the first BettingPros run.

ER gate sets under the rule:
- BettingPros panel: {DraftKings, BetMGM, Caesars, Hard Rock Bet, Fanatics}.
  PartyCasino is out (Entain skin of BetMGM -- one operator, one count);
  Fliff is out (sweepstakes book, not real-money); theScore Bet is out
  (Ontario, takes no US bets); FanDuel / bet365 / BetRivers / SugarHouse /
  PointsBet post zero ER rows in BP's feed and are out on the zero-rows
  clause.
- Action Network panel: {DraftKings 68, BetMGM 75, bet365 79, Caesars 123}.
  AN ids 15 (consensus series) and 30 (opening series) are not books;
  FanDuel 69 posts zero rows in AN's ER feed. All four members' native ids
  are already in the screen's REAL_BOOKS and the removed names contribute
  zero rows, so the unmodified screen's AN run IS the amended-gate run; it
  is re-executed here formally and must reproduce the revival's panel.

Encoding (BP frame only): the screen tests membership by book_id against
REAL_BOOKS {68, 69, 75, 79, 123, 71, 49} and uses ids only as opaque
membership / distinctness tokens. DraftKings -> 68, BetMGM -> 75,
Caesars -> 123 (their verified AN ids, as in the prior BP run);
Hard Rock Bet -> 71, Fanatics -> 49 (the two remaining slots, assigned
arbitrarily between the two books; NO identity claim in either namespace --
AN 71/49 never appear in any banked AN panel, and BP's own registry uses
the same numerals for PointsBet / Hard Rock Bet by coincidence). Every
other BP column gets a distinct id outside REAL_BOOKS, as before.
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.expanduser("~/workspace/mlb-betting-fixes/scripts"))
sys.path.insert(0, os.path.expanduser("~/workspace/beezy/er-revival-work/work"))
sys.path.insert(0, os.path.expanduser("~/workspace/beezy/er-bp-work/work"))
import discovery_screen as DS  # noqa: E402
from run_er_screen import build_er_adapter  # noqa: E402  (revival adapter, verbatim)
import run_bp_er_screen as BPS  # noqa: E402  (BP loader helpers, reused)

WORK = os.path.expanduser("~/workspace/beezy/er-bp-work")
OUT = os.path.join(WORK, "outputs")
REVIVAL = os.path.expanduser("~/workspace/beezy/er-revival-work")
os.makedirs(OUT, exist_ok=True)

# Amended BP gate encoding (see module docstring).
GATE_BOOK_IDS = {"DraftKings": 68, "BetMGM": 75, "Caesars": 123,
                 "Hard Rock Bet": 71, "Fanatics": 49}
OTHER_BOOK_IDS = {}
_n = 900
for _b in BPS.BOOK_COLS:
    if _b not in GATE_BOOK_IDS:
        OTHER_BOOK_IDS[_b] = _n
        _n += 1
BOOK_IDS = {**GATE_BOOK_IDS, **OTHER_BOOK_IDS}
GATE_COLS = list(GATE_BOOK_IDS)


def build_frames_amended(raw: pd.DataFrame) -> list[pd.DataFrame]:
    """Same reshaping as run_bp_er_screen.build_frames, amended BOOK_IDS."""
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
        for book in BPS.BOOK_COLS:
            if book == "ESPNBet":
                continue
            o, u = BPS.book_odds(r, book)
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


def full_run(frames, adapter, min_books):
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
    if len(s):
        feat = DS.trailing_features(adapter["actuals"], "earned_runs", s,
                                    adapter["ambiguous"])
        oos = DS.walk_forward(feat)
    else:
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


def main() -> int:
    adapter = build_er_adapter()
    result = {"amendment": "gate-set redefinition, Nov 19, 2026 (see memo)",
              "panels": {}}

    # ---------------- BettingPros panel (primary) ----------------
    raw = BPS.load_bp_csvs()
    # amended-set depth: two-sided member books per pitcher-game
    pg = raw.drop_duplicates(["Date", "Player"]).copy()
    depth = pg.apply(lambda r: sum(1 for b in GATE_COLS if BPS.two_sided(r, b)),
                     axis=1)
    bp_depth = {str(k): int(v) for k, v in depth.value_counts().sort_index().items()}
    frames = build_frames_amended(raw)

    base, panel_b, s_b, _ = full_run(frames, adapter, 1)
    # min_books=1 run is accounting only; strip its score/verdict fields
    base = {k: v for k, v in base.items()
            if k not in ("metrics", "verdict", "verdict_reasons", "n_oos_pre_floor")}
    formal, panel4, s4, oos4 = full_run(frames, adapter, 4)
    result["panels"]["bettingpros"] = {
        "gate_set": GATE_COLS,
        "gate_encoding": GATE_BOOK_IDS,
        "depth_amended_set_per_pitcher_game": bp_depth,
        "pitcher_games": int(len(pg)),
        "min_books_1_accounting": base,
        "formal_min_books_4": formal}
    if len(s4):
        s4.to_parquet(os.path.join(OUT, "bp_er_formal_settled_panel.parquet"))
    if oos4 is not None and len(oos4):
        oos4.to_parquet(os.path.join(OUT, "bp_er_formal_oos.parquet"))
    print(f"BP amended gate: panel={len(panel4)} settled={len(s4)} "
          f"verdict={formal.get('verdict')} {formal.get('verdict_reasons')}",
          flush=True)
    print(json.dumps(formal.get("metrics", {}), indent=1, default=str), flush=True)

    # ---------------- Action Network panel (formal re-execution) ----------------
    an_frames = DS.load_market_frames(os.path.join(REVIVAL, "cache"),
                                      "mlb", "earned_runs")
    raw_an = pd.concat(an_frames, ignore_index=True) if an_frames else pd.DataFrame()
    raw_books = sorted(int(b) for b in raw_an["book_id"].unique()) if len(raw_an) else []
    an_formal, panel_an, s_an, _ = full_run(an_frames, adapter, 4)
    result["panels"]["actionnetwork"] = {
        "gate_set": ["DraftKings (68)", "BetMGM (75)", "bet365 (79)",
                     "Caesars (123)"],
        "raw_book_ids_in_feed": raw_books,
        "note": ("Amended AN set's ids are all native members of the screen's "
                 "REAL_BOOKS; ids 15/30 are the consensus/opening series (not "
                 "books) and 69/71/49 contribute zero rows, so this "
                 "unmodified-screen run is the amended-gate run."),
        "formal_min_books_4": an_formal}
    print(f"AN amended gate: panel={len(panel_an)} settled={len(s_an)} "
          f"verdict={an_formal.get('verdict')} {an_formal.get('verdict_reasons')}",
          flush=True)

    with open(os.path.join(OUT, "er_formal_redefined_result.json"), "w") as fh:
        json.dump(result, fh, indent=1, default=str)
    print("wrote", os.path.join(OUT, "er_formal_redefined_result.json"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
