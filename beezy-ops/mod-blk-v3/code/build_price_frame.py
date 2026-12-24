"""MOD-BLK-v3 data step 2: rebuild the NBA blocks closing-price frame.

Re-runs the repo's own extraction logic (beezy-ops/backtest-frame/
extract_bp.py, run_nba, family "blocks") against local copies of the
BettingPros library daily parquets, with the two VM-only inputs swapped for
GCS-mirrored equivalents:
  * games.parquet (date + tricodes)  ->  engine-build team_game + team_map
  * duck02 player_game_repaired      ->  same file, from the mod48 mirror
The extraction functions (close_rows, prop_consensus, prop_books_long,
surname_norm, et_date) are imported from extract_bp.py unchanged; only the
loader (GCS reader) is replaced by a local-file reader with the library's
own read-time repair (drop odds < -100,000).

Usage: build_price_frame.py <bp_blocks_dir> <duck02_pg.parquet> <team_game.parquet>
                            <team_map.parquet> <out_dir>
"""
import json
import sys
import types
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
BF = HERE.parent.parent / "backtest-frame"

# extract_bp imports the GCS reader at import time; stub it (never called).
_stub = types.ModuleType("reader")
_stub.load = None
sys.modules["reader"] = _stub
sys.path.insert(0, str(BF))
import extract_bp as E  # noqa: E402

SPAN = ("2022-10-01", "2026-06-30")


def load_local(bp_dir: Path, start: str, end: str) -> pd.DataFrame:
    frames = []
    for f in sorted(bp_dir.glob("*.parquet")):
        d = f.stem
        if start <= d <= end:
            frames.append(pd.read_parquet(f))
    df = pd.concat(frames, ignore_index=True)
    df = df[~(df["odds"] < -100_000)]
    return df.sort_values("date").reset_index(drop=True)


def main(bp_dir, duck_path, tg_path, tm_path, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    tg = pd.read_parquet(tg_path)
    tm = pd.read_parquet(tm_path)
    tri_of_team = dict(zip(tm["team_id"], tm["tricode"]))
    date_of_game = dict(zip(tg["game_id"],
                            pd.to_datetime(tg["game_date"]).dt.strftime("%Y-%m-%d")))
    duck = pd.read_parquet(duck_path)
    duck["date"] = duck["game_id"].map(date_of_game)
    duck["surname"] = duck["player_name"].map(E.surname_norm)
    duck["tri"] = duck["team_id"].map(tri_of_team)
    duck_idx = {}
    for i, (d, s) in enumerate(zip(duck["date"].values, duck["surname"].values)):
        if isinstance(d, str):
            duck_idx.setdefault((d, s), []).append(i)
    rec = duck[["person_id", "tri", "blk"]].to_dict("records")

    df = load_local(Path(bp_dir), *SPAN)
    c = E.close_rows(df)
    c["et_date"] = E.et_date(c["scheduled"])
    cons = E.prop_consensus(c, ["event_id", "player_id"])
    books = E.prop_books_long(c, ["event_id", "player_id", "et_date"])
    pg = c.drop_duplicates(subset=["event_id", "player_id"])[
        ["event_id", "player_id", "player", "away", "home", "et_date"]].copy()
    pg["surname"] = pg["player"].map(E.surname_norm)
    j_person, j_real = {}, {}
    joined = amb = miss = 0
    for r in pg.itertuples():
        cands = duck_idx.get((r.et_date, r.surname), [])
        ok = [i for i in cands if rec[i]["tri"] in (r.away, r.home)]
        key = (r.event_id, r.player_id)
        if len(ok) == 1:
            joined += 1
            j_person[key] = rec[ok[0]]["person_id"]
            j_real[key] = float(rec[ok[0]]["blk"])
        elif len(ok) > 1:
            amb += 1
        else:
            miss += 1
    keys = list(zip(pg["event_id"], pg["player_id"]))
    pg["duck_person_id"] = [j_person.get(k) for k in keys]
    pg["realized"] = [j_real.get(k, np.nan) for k in keys]
    cons = cons.merge(pg, on=["event_id", "player_id"], how="left")
    cons.to_parquet(out / "nba_prices_blocks.parquet", index=False)
    books.to_parquet(out / "nba_prices_blocks_books.parquet", index=False)
    n_pg = cons.drop_duplicates(subset=["event_id", "player_id"]).shape[0]
    cov = {"library_rows_span": int(len(df)), "close_rows": int(len(c)),
           "player_games_priced": int(n_pg), "rungs_priced": int(len(cons)),
           "joined_player_games": joined, "ambiguous": amb, "unmatched": miss,
           "join_rate": joined / n_pg, "k3_rungs": int(cons["k3"].sum()),
           "tricodes_in_events_not_in_team_map": sorted(
               (set(pg["away"]) | set(pg["home"])) - set(tri_of_team.values()))}
    (out / "price_frame_coverage.json").write_text(json.dumps(cov, indent=1))
    print(json.dumps(cov, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:6])
