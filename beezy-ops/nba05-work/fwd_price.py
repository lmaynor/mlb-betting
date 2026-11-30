"""NBA-05 forward pricing: decision rows -> master identity join -> ship_noabs engine prices as-of.
Mirrors scripts/nba_engine_vs_market.py's fail-closed identity discipline. Output: work_fwd/priced.parquet"""
import os, sys, json, logging
sys.path.insert(0, "/home/hatch/workspace/mlb-betting-nba05")
os.chdir("/home/hatch/workspace/mlb-betting-nba05")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("fwd_price")

import pandas as pd
import scripts.nba_engine_vs_market as EVM
from ev import daily_projections as DP
from mlb_core.data.player_names import PlayerResolver
from nba.props import engine_eval as EE

EVM.VARIANTS = {"ship_noabs": ("new", False, True)}
B = "/home/hatch/workspace/beezy/nba05-work"

d = pd.read_parquet(f"{B}/work_fwd/decision.parquet")
index, dnp = EVM.load_master(f"{B}/player_boxscores_master.csv")

pos, by_date, pids = {}, {}, {}
for name, rows in index.items():
    for j, r in enumerate(rows):
        pid = r.get("player_id")
        pos[(pid, r["_date"])] = (name, j)
        pids.setdefault(name, set()).add(pid)
        by_date.setdefault(r["_date"], []).append(
            {"player_id": pid, "full_name": r.get("name"), "team": r.get("team_abbr")})

def canon(x):
    return DP.canon_team("nba", x)

resolvers, hits, why = {}, [], []
for rec in d.itertuples(index=False):
    day = rec.game_date_utc
    rows = by_date.get(day)
    if rows is None:
        why.append("no_master_day"); hits.append(None); continue
    rs = resolvers.get(day) or resolvers.setdefault(day, PlayerResolver(rows))
    pid, how = rs.resolve(str(rec.player))
    if pid is None:
        why.append("ambiguous" if how == "ambiguous" else "unresolved"); hits.append(None); continue
    hit = pos.get((pid, day))
    if hit is None:
        why.append("no_master_row"); hits.append(None); continue
    name, j = hit
    r = index[name][j]
    if r["team_abbr"] not in {canon(rec.home), canon(rec.away)}:
        why.append("team_mismatch"); hits.append(None); continue
    if len(pids[name]) > 1:
        why.append("namesake_history"); hits.append(None); continue
    y = EE._actual(r, rec.stat)
    if y is None or y != y:
        why.append("no_outcome"); hits.append(None); continue
    why.append(None); hits.append((name, j, float(y)))

d["_hit"], d["_why"] = hits, why
from collections import Counter
log.info("join coverage: %s", Counter(w for w in why))
ok = d[d["_why"].isna()].copy()
ok["name_key"] = [h[0] for h in ok["_hit"]]
ok["j"] = [h[1] for h in ok["_hit"]]
ok["y"] = [h[2] for h in ok["_hit"]]
ok["over"] = (ok["y"] > ok["line"]).astype(float)

R = EVM.Replayer(index, dnp)
groups = {}
for idx, r in ok.iterrows():
    groups.setdefault((str(r.commence)[:7], r.name_key, int(r.j)), []).append((int(idx), r.stat, float(r.line)))
priced = {}
for block in sorted({b for b, _, _ in groups}):
    targets = [(n, j, ps) for (b, n, j), ps in groups.items() if b == block]
    for pidx, vname, mu, p in R.price_block(block, targets):
        priced[pidx] = p
    log.info("block %s priced (cum %d)", block, len(priced))
ok["p_model"] = [priced.get(i) for i in ok.index]
n_priced = int(ok["p_model"].notna().sum())
log.info("priced %d of %d joined rows", n_priced, len(ok))
ok = ok[ok["p_model"].notna()].drop(columns=["_hit", "_why"])
ok.to_parquet(f"{B}/work_fwd/priced.parquet", index=False)
print("forward priced rows:", len(ok), "| by stat:", ok.stat.value_counts().to_dict())
print("days:", ok.game_date_utc.nunique(), ok.game_date_utc.min(), "->", ok.game_date_utc.max())
