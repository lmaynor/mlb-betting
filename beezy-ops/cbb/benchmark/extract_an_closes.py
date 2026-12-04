"""Extract Action Network NCAAB closing lines from the banked GCS mirror.

Sources (benchmark/an_raw/, mirrored from
gs://concrete-crow-445205-m4-mlb-data/Odds/actionnetwork_ncaab/gamelines/):
- *.json.gz : raw AN API payloads; per game, boxscore.latest_odds.game is the
  final (closing) consensus state, and teams[] carries names + AN team ids.
- *.parquet : flattened per-book market rows (books: consensus, open,
  draftkings, fanduel, book_71); the consensus rows are the closing state and
  the 'open' book rows are the opening lines.

Output: benchmark/an_closes.parquet — one row per AN event with closing
consensus moneyline / spread / total (and openers where the parquet sink has
them), team names/abbrs, start time, and final scores where the payload has
them. Matching to ESPN game_id happens in match_benchmark.py.

Caveat (measured Nov 29, 2026): the bank is a tracked subset, ~7-19 games per
day vs ~50-150 played — it skews to marquee/bettable games. It is the only
banked NCAAB closing-line history; treat grading on it as grading on the
AN-covered subset, not the full slate.
"""
import glob
import gzip
import json
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "an_raw")
OUT = os.path.join(HERE, "an_closes.parquet")


def from_json_gz(path):
    with gzip.open(path, "rt") as f:
        d = json.load(f)
    rows = []
    for g in d.get("games", []):
        if g.get("status") != "complete":
            continue
        teams = {t["id"]: t for t in g.get("teams", [])}
        away = teams.get(g["away_team_id"], {})
        home = teams.get(g["home_team_id"], {})
        lo = ((g.get("boxscore") or {}).get("latest_odds") or {}).get("game") or {}
        bs = g.get("boxscore") or {}
        rows.append({
            "an_event_id": g["id"],
            "an_season": g.get("season"),
            "start_time_utc": g.get("start_time"),
            "away_an_id": g["away_team_id"], "home_an_id": g["home_team_id"],
            "away_name": away.get("location"), "home_name": home.get("location"),
            "away_full": away.get("full_name"), "home_full": home.get("full_name"),
            "away_abbr": away.get("abbr"), "home_abbr": home.get("abbr"),
            "ml_home": lo.get("ml_home"), "ml_away": lo.get("ml_away"),
            "spread_home": lo.get("spread_home"),
            "spread_home_price": lo.get("spread_home_line"),
            "spread_away_price": lo.get("spread_away_line"),
            "total": lo.get("total"),
            "over_price": lo.get("over"), "under_price": lo.get("under"),
            "final_home": bs.get("total_home_points"),
            "final_away": bs.get("total_away_points"),
            "src": "json",
        })
    return rows


def from_parquet(path):
    df = pd.read_parquet(path)
    df = df[(df["period"] == "event") & (~df["is_live"].fillna(False))]
    rows = []
    for (ev, book), gdf in df.groupby(["event_id", "book_name"]):
        rec = {"an_event_id": int(ev), "book": book,
               "start_time_utc": gdf["start_time"].iloc[0],
               "home_abbr": gdf["home_abbr"].iloc[0], "away_abbr": gdf["away_abbr"].iloc[0]}
        for mt, sub in gdf.groupby("market_type"):
            if mt == "moneyline":
                for _, r in sub.iterrows():
                    rec["ml_home" if r["side"] == "home" else "ml_away"] = r["odds"]
            elif mt == "spread":
                for _, r in sub.iterrows():
                    if r["side"] == "home":
                        rec["spread_home"] = r["line"]
                        rec["spread_home_price"] = r["odds"]
                    else:
                        rec["spread_away_price"] = r["odds"]
            elif mt == "total":
                for _, r in sub.iterrows():
                    rec["total"] = r["line"]
                    rec["over_price" if r["side"] == "over" else "under_price"] = r["odds"]
        rows.append(rec)
    return rows


def main():
    jrows = []
    for p in sorted(glob.glob(os.path.join(RAW, "*.json.gz"))):
        try:
            jrows.extend(from_json_gz(p))
        except Exception as e:
            print(f"WARN json {os.path.basename(p)}: {e}")
    jdf = pd.DataFrame(jrows).drop_duplicates("an_event_id", keep="first")
    print(f"json events: {len(jdf)}")

    prows = []
    for p in sorted(glob.glob(os.path.join(RAW, "*.parquet"))):
        try:
            prows.extend(from_parquet(p))
        except Exception as e:
            print(f"WARN parquet {os.path.basename(p)}: {e}")
    pdf = pd.DataFrame(prows)
    print(f"parquet event-book rows: {len(pdf)}")
    cons = pdf[pdf["book"] == "consensus"].drop(columns=["book"]).rename(
        columns={c: c for c in pdf.columns})
    opn = pdf[pdf["book"] == "open"].drop(columns=["book"]).rename(columns={
        "ml_home": "open_ml_home", "ml_away": "open_ml_away",
        "spread_home": "open_spread_home", "spread_home_price": "open_spread_home_price",
        "spread_away_price": "open_spread_away_price", "total": "open_total",
        "over_price": "open_over_price", "under_price": "open_under_price"})
    cons = cons.drop_duplicates("an_event_id", keep="first")
    opn = opn.drop_duplicates("an_event_id", keep="first")[
        ["an_event_id"] + [c for c in opn.columns if c.startswith("open_")]]
    print(f"parquet consensus events: {len(cons)}, with openers: {len(opn)}")

    merged = jdf.merge(cons, on="an_event_id", how="outer", suffixes=("", "_pq"))
    # fill gaps in json rows from parquet consensus
    for c in ["ml_home", "ml_away", "spread_home", "spread_home_price",
              "spread_away_price", "total", "over_price", "under_price"]:
        pq = c + "_pq"
        if pq in merged:
            merged[c] = merged[c].fillna(merged[pq])
            merged = merged.drop(columns=[pq])
    for c in ["start_time_utc", "home_abbr", "away_abbr"]:
        pq = c + "_pq"
        if pq in merged:
            merged[c] = merged[c].fillna(merged[pq])
            merged = merged.drop(columns=[pq])
    merged["src"] = merged["src"].fillna("parquet")
    merged = merged.merge(opn, on="an_event_id", how="left")
    merged.to_parquet(OUT, index=False)
    print(f"an_closes rows: {len(merged)}")
    print("with ML:", merged["ml_home"].notna().sum(),
          "| spread:", merged["spread_home"].notna().sum(),
          "| total:", merged["total"].notna().sum(),
          "| openers:", merged["open_spread_home"].notna().sum() if "open_spread_home" in merged else 0)


if __name__ == "__main__":
    main()
