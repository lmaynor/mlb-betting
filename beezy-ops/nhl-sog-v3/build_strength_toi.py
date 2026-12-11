"""Per-game strength-state TOI (EV 5v5 / PP 5v4 / PK 4v5 / other) per skater,
reconstructed from the official shift charts banked in the nhl-advanced folder
(the BNK-18/QoC bank's raw layer: raw_shifts/<season>/<game_id>.json for all
3,936 regular-season games 2023-24..2025-26, plus the HTML TOI fallback
parquet for the 57 feed-gap games of 2024-25).

Classification matches the BNK-18 MoneyPuck situation convention exactly:
  EV  = both teams at 5 skaters
  PP  = player's team at 5 skaters, opponents at 4
  PK  = player's team at 4 skaters, opponents at 5
  OTH = everything else (4v4, 3v3, 5v3, 6v5 goalie pulls, ...)
Goalies are excluded from skater counts and receive no rows.

Method per period: breakpoints from all shift starts/ends; team skater counts
per segment from diff arrays; per-class cumulative duration curves per team
perspective; each shift's class seconds read off the curves by difference.
Output: outputs/strength_toi_game.parquet (game_id, player_id, toi_ev_s,
toi_pp_s, toi_pk_s, toi_oth_s) and outputs/strength_toi_validation.json
(season-split reconciliation vs BNK-18 player_strength_toi.csv).
"""
import json
import os
import numpy as np
import pandas as pd

ROOT = "/home/hatch/workspace/beezy"
ADV = f"{ROOT}/nhl-advanced"
OUT = f"{ROOT}/nhl-sog-v3/outputs"
NHL = f"{ROOT}/res07-work/data/nhlroot/NHL"

box = pd.read_csv(f"{NHL}/skater_boxscores_master.csv",
                  usecols=["game_id", "season_year", "game_type", "player_id",
                           "team_id", "played", "toi_sec"])
box = box[(box.game_type == 2) & (box.season_year >= 2023) & (box.season_year <= 2025)]
# goalies come from the GOALIE box master (the skater master has none)
gbox = pd.read_csv(f"{NHL}/goalie_boxscores_master.csv",
                   usecols=["game_id", "player_id"])
goalie_pg = set(zip(gbox.game_id, gbox.player_id))
team_pg = {(r.game_id, r.player_id): r.team_id
           for r in box.itertuples(index=False)}

html = pd.read_parquet(f"{ADV}/qoc_shifts_html_2024.parquet")
html_games = {}
for gid, g in html.groupby("game_id"):
    html_games[int(gid)] = [(int(r.player_id), int(r.period),
                             int(r.start_sec), int(r.end_sec))
                            for r in g.itertuples(index=False)]


def mmss(s):
    m, sec = s.split(":")
    return int(m) * 60 + int(sec)


def game_strength_toi(shifts):
    """shifts: list of (player_id, team_id, period, start_s, end_s), skaters only.
    Returns dict player_id -> np.array [ev, pp, pk, oth] seconds."""
    res = {}
    if not shifts:
        return res
    teams = sorted({s[1] for s in shifts})
    if len(teams) != 2:
        return res
    t0, t1 = teams
    by_period = {}
    for pid, tid, per, st, en in shifts:
        if en <= st or per >= 5:  # zero-length or shootout
            continue
        by_period.setdefault(per, []).append((pid, tid, st, en))
    for per, ivs in by_period.items():
        bp = np.unique(np.array([x[2] for x in ivs] + [x[3] for x in ivs],
                                dtype=float))
        if len(bp) < 2:
            continue
        idx = {v: i for i, v in enumerate(bp)}
        nb = len(bp) - 1
        diff0 = np.zeros(len(bp))
        diff1 = np.zeros(len(bp))
        for pid, tid, st, en in ivs:
            d = diff0 if tid == t0 else diff1
            d[idx[float(st)]] += 1
            d[idx[float(en)]] -= 1
        cnt0 = np.cumsum(diff0)[:-1]
        cnt1 = np.cumsum(diff1)[:-1]
        dur = np.diff(bp)
        # class per segment, team t0 perspective: 0 ev, 1 pp, 2 pk, 3 oth
        cls0 = np.full(nb, 3, dtype=int)
        cls0[(cnt0 == 5) & (cnt1 == 5)] = 0
        cls0[(cnt0 == 5) & (cnt1 == 4)] = 1
        cls0[(cnt0 == 4) & (cnt1 == 5)] = 2
        # team t1 perspective swaps pp/pk
        cls1 = cls0.copy()
        cls1[cls0 == 1] = 2
        cls1[cls0 == 2] = 1
        cums = []
        for cls in (cls0, cls1):
            cums.append(np.stack(
                [np.concatenate([[0.0], np.cumsum(dur * (cls == k))])
                 for k in range(4)]))
        for pid, tid, st, en in ivs:
            cum = cums[0] if tid == t0 else cums[1]
            i0, i1 = idx[float(st)], idx[float(en)]
            cur = res.get(pid)
            add = cum[:, i1] - cum[:, i0]
            if cur is None:
                res[pid] = add
            else:
                cur += add
    return res


rows = []
coverage = {"json_games": 0, "html_games": 0, "empty_games": 0}
for season in (2023, 2024, 2025):
    folder = f"{ADV}/raw_shifts/{season}"
    for fn in sorted(os.listdir(folder)):
        gid = int(fn.replace(".json", ""))
        with open(f"{folder}/{fn}") as f:
            payload = json.load(f)
        data = payload.get("data") or []
        shifts = []
        if data:
            coverage["json_games"] += 1
            for s in data:
                pid = int(s["playerId"])
                if (gid, pid) in goalie_pg:
                    continue
                shifts.append((pid, int(s["teamId"]), int(s["period"]),
                               mmss(s["startTime"]), mmss(s["endTime"])))
        elif gid in html_games:
            coverage["html_games"] += 1
            for pid, per, st, en in html_games[gid]:
                if (gid, pid) in goalie_pg:
                    continue
                tid = team_pg.get((gid, pid))
                if tid is None:
                    continue
                shifts.append((pid, int(tid), per, st, en))
        else:
            coverage["empty_games"] += 1
            continue
        res = game_strength_toi(shifts)
        for pid, v in res.items():
            if v.sum() > 0:
                rows.append((gid, pid, v[0], v[1], v[2], v[3]))

st = pd.DataFrame(rows, columns=["game_id", "player_id", "toi_ev_s", "toi_pp_s",
                                 "toi_pk_s", "toi_oth_s"])
st.to_parquet(f"{OUT}/strength_toi_game.parquet", index=False)
print("coverage:", coverage, "rows:", len(st), flush=True)

# ---------------------------------------------------------- validation vs BNK-18
bnk = pd.read_csv(f"{ADV}/player_strength_toi.csv")
mine = st.copy()
mine["season_start"] = mine.game_id.astype(str).str[:4].astype(int)
agg = mine.groupby(["player_id", "season_start"]).agg(
    ev=("toi_ev_s", "sum"), pp=("toi_pp_s", "sum"), pk=("toi_pk_s", "sum"),
    oth=("toi_oth_s", "sum")).reset_index()
j = bnk.merge(agg, on=["player_id", "season_start"], how="inner")
val = {"n_player_seasons_joined": int(len(j)), "by_season": {}}
for sname, mine_c, bnk_c in (("ev", "ev", "toi_ev_5on5_sec"),
                             ("pp", "pp", "toi_pp_5on4_sec"),
                             ("pk", "pk", "toi_pk_4on5_sec")):
    jj = j[j[bnk_c] >= 600]
    pct = (jj[mine_c] - jj[bnk_c]) / jj[bnk_c] * 100
    val[sname] = {"n_ge600s": int(len(jj)), "median_pct_diff": float(pct.median()),
                  "within_2pct": float((pct.abs() <= 2).mean()),
                  "within_5pct": float((pct.abs() <= 5).mean())}
for season, g in j.groupby("season_start"):
    jj = g[g.toi_ev_5on5_sec >= 600]
    pct = (jj.ev - jj.toi_ev_5on5_sec) / jj.toi_ev_5on5_sec * 100
    val["by_season"][str(int(season))] = {
        "ev_median_pct_diff": float(pct.median()),
        "ev_within_5pct": float((pct.abs() <= 5).mean())}
with open(f"{OUT}/strength_toi_validation.json", "w") as f:
    json.dump(val, f, indent=1)
print(json.dumps(val, indent=1))
