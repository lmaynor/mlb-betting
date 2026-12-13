"""Join forecasts, BettingPros lines and nflverse actuals into the study
dataset.

Outputs:
  outputs/player_games.csv  one row per (game, player, market):
    trailing expectation mu, actual, forecast bands, consensus open/close
    lines (shading inputs).
  outputs/book_rows.parquet one row per (game, player, market, book):
    open and close two-sided quotes (line/odds per side + stamps).

Joins:
  lines -> games: (scheduled date, away, home). Team codes live in two
    spaces (nflverse vs BettingPros), so BOTH sides are canonicalized
    into nflverse space before the key is built (OPS-146; the OPS-145
    defect applied a games->book alias map to the lines side and the
    Rams silently never matched). The match report carries per-team
    matched/unmatched event counts, and a franchise with events in the
    bank but zero matched events fails the build loudly.
  lines -> actuals: normalized player name + the player's team that week
    must be one of the event's two teams; position group must match the
    market family. Match rate is printed — read it before trusting grades.
"""
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent

MARKETS = {
    "passing-yards": ("passing_yards", "QB"),
    "passing-completions": ("completions", "QB"),
    "passing-touchdowns": ("passing_tds", "QB"),
    "receiving-yards": ("receiving_yards", "WRTE"),
    "receptions": ("receptions", "WRTE"),
}
# Canonical code space for every join in this build is nflverse space.
# BettingPros writes the Rams as LAR and Jacksonville as JAC where
# nflverse writes LA and JAX (WSH is the ESPN spelling of WAS). The
# nflverse side itself is era-coded before 2020 (OAK/SD/STL); the study
# window starts 2024, but canonicalize that side too so the key build
# never depends on which seasons are in the file.
BOOK_TO_NFLVERSE = {"LAR": "LA", "JAC": "JAX", "WSH": "WAS"}
NFLVERSE_ERA_ALIAS = {"OAK": "LV", "SD": "LAC", "STL": "LA"}


def canon_book(code):
    return BOOK_TO_NFLVERSE.get(code, code)


def canon_nflverse(code):
    return NFLVERSE_ERA_ALIAS.get(code, code)


def norm_name(s: str) -> str:
    s = str(s).lower().replace(".", "").replace("'", "")
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", s)
    return re.sub(r"\s+", " ", s).strip()


def band(w):
    if pd.isna(w):
        return None
    if w < 10:
        return "<10"
    if w < 15:
        return "10-14"
    if w < 20:
        return "15-19"
    return "20+"


def main():
    games = pd.read_csv(ROOT / "data" / "games.csv", low_memory=False)
    games = games[
        (games.season >= 2024) & (games.game_type == "REG") & (games.gameday <= "2026-11-26")
    ].copy()
    fc = pd.read_csv(ROOT / "outputs" / "game_forecasts.csv")
    games = games.merge(fc, on="game_id", how="inner", suffixes=("", "_fc"))
    games["band_fc"] = games.fc_day1_wind.map(band)
    games["band_rec"] = games.recorded_wind.map(band)
    print(f"outdoor games with forecasts: {len(games)}")
    print("forecast band counts:", games.band_fc.value_counts(dropna=False).to_dict())

    # ---- actuals + trailing expectations -------------------------------
    stats = []
    for y in [2023, 2024, 2025, 2026]:
        d = pd.read_csv(ROOT / "data" / f"stats_player_week_{y}.csv", low_memory=False)
        d = d[d.season_type == "REG"]
        stats.append(d)
    stats = pd.concat(stats, ignore_index=True)
    stats["norm"] = stats.player_display_name.map(norm_name)
    game_date = games.set_index("game_id")["gameday"].to_dict()
    # all games (incl. indoor) count toward trailing form; dates from games.csv full
    allg = pd.read_csv(ROOT / "data" / "games.csv", low_memory=False)
    all_dates = allg.set_index("game_id")["gameday"].to_dict()
    stats["gameday"] = stats.game_id.map(all_dates)

    stat_cols = ["passing_yards", "completions", "passing_tds", "receiving_yards", "receptions"]
    for c in stat_cols:
        stats[c] = pd.to_numeric(stats[c], errors="coerce").fillna(0)

    # trailing mu per (player, stat): same-season prior games w=1, prior season w=0.5
    stats = stats.sort_values(["player_id", "gameday", "week"]).reset_index(drop=True)
    mu = {c: np.full(len(stats), np.nan) for c in stat_cols}
    wsum = np.zeros(len(stats))
    for pid, idx in stats.groupby("player_id").groups.items():
        idx = sorted(idx, key=lambda i: (stats.at[i, "gameday"], stats.at[i, "week"]))
        hist = []  # (season, {stat: val})
        for i in idx:
            season = stats.at[i, "season"]
            num = {c: 0.0 for c in stat_cols}
            den = 0.0
            for hseason, hvals in hist:
                w = 1.0 if hseason == season else (0.5 if hseason == season - 1 else 0.0)
                if w == 0:
                    continue
                den += w
                for c in stat_cols:
                    num[c] += w * hvals[c]
            if den > 0:
                for c in stat_cols:
                    mu[c][i] = num[c] / den
                wsum[i] = den
            hist.append((season, {c: stats.at[i, c] for c in stat_cols}))
    for c in stat_cols:
        stats[f"mu_{c}"] = mu[c]
    stats["prior_wgames"] = wsum

    act = stats[
        stats.game_id.isin(set(games.game_id))
        & (stats.season >= 2024)
    ][["game_id", "player_id", "norm", "player_display_name", "position", "team",
       "gameday"] + stat_cols + [f"mu_{c}" for c in stat_cols] + ["prior_wgames"]].copy()

    # ---- lines ----------------------------------------------------------
    gkey = {}
    for r in games.itertuples():
        gkey[(str(r.gameday), canon_nflverse(r.away_team),
              canon_nflverse(r.home_team))] = r.game_id

    pg_rows, book_frames = [], []
    match_report = {}
    for series, (stat, family) in MARKETS.items():
        lines = pd.read_parquet(ROOT / "data" / "lines" / f"{series}.parquet")
        lines["gameday"] = lines.date.astype(str)
        lines["away_n"] = lines.away.map(canon_book)
        lines["home_n"] = lines.home.map(canon_book)
        lines["game_id"] = [
            gkey.get((d, a, h)) for d, a, h in zip(lines.gameday, lines.away_n, lines.home_n)
        ]
        n_events = lines.event_id.nunique()
        # per-team match accounting (OPS-146): events in bank vs matched,
        # per franchise, in canonical (nflverse) codes
        ev = lines[["event_id", "away_n", "home_n", "game_id"]].drop_duplicates("event_id")
        per_team = {}
        for t in sorted(set(ev.away_n) | set(ev.home_n)):
            in_bank = int(((ev.away_n == t) | (ev.home_n == t)).sum())
            matched_ev = int((((ev.away_n == t) | (ev.home_n == t))
                               & ev.game_id.notna()).sum())
            per_team[t] = {"events_in_bank": in_bank,
                           "events_matched": matched_ev,
                           "events_unmatched": in_bank - matched_ev,
                           "matched_player_games": 0}
        lines = lines[lines.game_id.notna()].copy()
        lines["norm"] = lines.player.map(norm_name)
        # BP 'team' is the player's CURRENT team (profile: never use it) and
        # BP 'position' is redundant; drop both so the stats-side columns win.
        lines = lines.drop(columns=["team", "position"], errors="ignore")
        lines = lines.rename(columns={"player_id": "bp_player_id"})
        # actuals for this market's family
        if family == "QB":
            cand = act[act.position == "QB"]
        else:
            cand = act[act.position.isin(["WR", "TE"])]
        cand = cand[["game_id", "norm", "team", "player_id", "player_display_name",
                     "position", stat, f"mu_{stat}", "prior_wgames"]]
        cand = cand.rename(columns={stat: "actual", f"mu_{stat}": "mu",
                                    "team": "team_actual"})
        merged = lines.merge(cand, on=["game_id", "norm"], how="inner")
        merged = merged[
            merged.apply(lambda r: r["team_actual"] in (r["away_n"], r["home_n"]), axis=1)
        ]
        pg_by_team = (merged.drop_duplicates(["game_id", "player_id"])
                      .groupby("team_actual").size())
        for t, d in per_team.items():
            d["matched_player_games"] = int(pg_by_team.get(t, 0))
        match_report[series] = {
            "events_in_bank": int(n_events),
            "rows": int(len(lines)),
            "matched_player_games": int(merged[["game_id", "player_id"]].drop_duplicates().shape[0]),
            "per_team": per_team,
        }
        merged["market"] = series
        book_frames.append(
            merged[["game_id", "player_id", "player_display_name", "position", "market",
                    "book", "book_kind", "side", "line", "odds", "updated", "is_main"]]
        )
        pg = merged.drop_duplicates(["game_id", "player_id"])[
            ["game_id", "player_id", "player_display_name", "position", "market", "mu", "actual", "prior_wgames"]
        ]
        pg_rows.append(pg)
        print(series, match_report[series])

    # ---- zero-match guard (OPS-146) -------------------------------------
    # A franchise with events in the bank but zero matched events in any
    # market, or zero matched player-games across all markets, is a
    # code-space seam silently dropping it (the OPS-145 Rams failure:
    # 45/45 events unmatched in all five markets, no signal raised).
    # Fail the build BEFORE any output is overwritten.
    zero_match = []
    pg_totals = {}
    for series, rep in match_report.items():
        for team, d in rep["per_team"].items():
            if d["events_in_bank"] > 0 and d["events_matched"] == 0:
                zero_match.append(
                    f"{team} in {series}: {d['events_in_bank']} events in bank, 0 matched")
            pg_totals[team] = pg_totals.get(team, 0) + d["matched_player_games"]
    for team in sorted(pg_totals):
        if pg_totals[team] == 0:
            zero_match.append(f"{team}: 0 matched player-games across all markets")
    if zero_match:
        raise SystemExit("BUILD FAILED — zero-match franchise(s):\n  "
                         + "\n  ".join(zero_match))

    pg = pd.concat(pg_rows, ignore_index=True)
    gmeta = games[["game_id", "season", "week", "gameday_x" if "gameday_x" in games else "gameday",
                   "kickoff_utc", "away_team", "home_team", "fc_day1_wind", "fc_day2_wind",
                   "fc_day1_gusts", "recorded_wind", "band_fc", "band_rec"]].copy()
    gmeta = gmeta.rename(columns={"gameday_x": "gameday"})
    pg = pg.merge(gmeta, on="game_id", how="left")

    books = pd.concat(book_frames, ignore_index=True)
    books.to_parquet(ROOT / "outputs" / "book_rows.parquet")

    # consensus open/close lines onto player_games for shading
    cons = books[books.book_kind == "consensus"]
    piv = (
        cons.sort_values("updated")
        .drop_duplicates(["game_id", "player_id", "market", "side"], keep="last")
        .pivot_table(index=["game_id", "player_id", "market"], columns="side", values="line", aggfunc="first")
        .reset_index()
        .rename(columns={"over": "consensus_close_line"})
    )
    pg = pg.merge(piv[["game_id", "player_id", "market", "consensus_close_line"]],
                  on=["game_id", "player_id", "market"], how="left")
    pg.to_csv(ROOT / "outputs" / "player_games.csv", index=False)
    print(f"player_games rows: {len(pg)}; book rows: {len(books)}")
    print("match report:", match_report)


if __name__ == "__main__":
    main()
