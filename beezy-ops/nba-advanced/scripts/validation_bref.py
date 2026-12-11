#!/usr/bin/env python3
"""External validation of the stint-derived on/off against Basketball-
Reference's own play-by-play on/off, at player x team x season grain
(BRef combined rows are labeled 2TM/3TM, not TOT, so the join is at team
grain via the positions bridge). Writes tables/bref_validation.json."""
import json

import pandas as pd

T = "/home/hatch/workspace/beezy/nba-advanced/tables"
bo = pd.read_parquet(f"{T}/bref_onoff.parquet")
pos = pd.read_parquet(f"{T}/positions.parquet")[
    ["person_id", "season", "team_id", "bref_id"]]
oo = pd.read_parquet(f"{T}/on_off.parquet")
gm = pd.read_parquet(
    "/home/hatch/workspace/beezy/live-sniper-signals/nba/data/games.parquet"
)[["home_team_id", "home_tricode"]].drop_duplicates()
tmap = dict(zip(gm.home_team_id, gm.home_tricode))
team = oo[oo.row_type == "team"][
    ["person_id", "season", "team_id", "net_on", "on_off_net", "minutes_on"]].copy()
team["tricode"] = team.team_id.map(tmap)
m = team.merge(pos, on=["person_id", "season", "team_id"]).merge(
    bo, on=["season", "bref_id", "tricode"])
m = m[m.minutes_on >= 500]
out = dict(
    pairs=int(len(m)),
    corr_net_on=float(m.net_on.corr(m.bref_oncourt_per100)),
    mae_net_on=float((m.net_on - m.bref_oncourt_per100).abs().mean()),
    corr_on_off=float(m.on_off_net.corr(m.bref_onoff_per100)),
    mae_on_off=float((m.on_off_net - m.bref_onoff_per100).abs().mean()))
print(json.dumps(out, indent=1))
with open(f"{T}/bref_validation.json", "w") as fh:
    json.dump(out, fh, indent=1)
