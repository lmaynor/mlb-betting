"""Pre-game injury/status lookup from the banked official injury reports.

Bank: ~/workspace/beezy/modeling-build1-cache/NBA/injuries/official/
<report_date>/report_<HHMM>.csv (the MOD-34 bank). Operative-report rule
(preregistered there, mirrored here): for a game on date D, consider the
report rows for that game (report dirs D-1 and D, game_date == D, the
game's matchup); the operative report is the newest with
report_ts_et <= tip - 30 minutes, else the newest at or before 17:30 ET
on D, else no report. Only the chosen report's rows are used.

Returns per-row `pregame_status` (e.g. 'Out', 'Questionable',
'Available', or None when the player is not listed / no report exists).
Everything here is pre-game information by construction: the report
timestamp cutoff is tip minus 30 minutes.
"""
import os
import re
import unicodedata
from typing import Dict, Optional, Tuple

import pandas as pd

BANK = os.path.expanduser(
    "~/workspace/beezy/modeling-build1-cache/NBA/injuries/official")


def norm_name(s) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", " ").replace("'", "").replace("-", " ")
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s)
    return re.sub(r"\s+", " ", s).strip()


def _parse_tip(game_time_et, date):
    m = re.match(r"\s*(\d{1,2}):(\d{2})", str(game_time_et))
    if not m:
        return None
    h, mi = int(m.group(1)), int(m.group(2))
    if h == 12:
        hh = 12
    elif h == 11:
        hh = 11
    elif 1 <= h <= 10:
        hh = h + 12
    else:
        return None
    return pd.Timestamp(date) + pd.Timedelta(hours=hh, minutes=mi)


def load_game_report(date_str: str, away_tri: str, home_tri: str):
    """(status_by_team {team_code: {norm_name: status}}, report_ts, tip)."""
    matchup = f"{away_tri}@{home_tri}"
    frames = []
    for delta in (-1, 0):
        d = (pd.Timestamp(date_str) + pd.Timedelta(days=delta)).date()
        day_dir = os.path.join(BANK, str(d))
        if not os.path.isdir(day_dir):
            continue
        for p in sorted(os.listdir(day_dir)):
            if not (p.startswith("report_") and p.endswith(".csv")):
                continue
            try:
                df = pd.read_csv(os.path.join(day_dir, p))
            except Exception:
                continue
            df = df[(df["game_date"] == date_str) & (df["matchup"] == matchup)]
            if len(df):
                frames.append(df)
    if not frames:
        return {}, None, None
    allr = pd.concat(frames, ignore_index=True)
    allr["report_ts_et"] = pd.to_datetime(
        allr["report_ts_et"], format="mixed", utc=True) \
        .dt.tz_convert("America/New_York").dt.tz_localize(None)
    tip = _parse_tip(allr["game_time_et"].iloc[0], date_str)
    cutoff = (tip - pd.Timedelta(minutes=30)) if tip is not None else \
        pd.Timestamp(date_str) + pd.Timedelta(hours=17, minutes=30)
    elig = allr[allr["report_ts_et"] <= cutoff]
    if not len(elig):
        return {}, None, tip
    ts = elig["report_ts_et"].max()
    chosen = elig[elig["report_ts_et"] == ts]
    out: Dict[str, Dict[str, str]] = {}
    for r in chosen.itertuples(index=False):
        out.setdefault(str(r.team_code), {})[norm_name(r.player)] = str(r.status).strip()
    return out, str(ts), tip


def attach_pregame_status(df: pd.DataFrame,
                          team_game_path: str,
                          team_map_path: str,
                          person_map_path: str) -> pd.DataFrame:
    """Add a `pregame_status` column to a frame with game_id, person_id,
    team_id, game_date. One bank lookup per distinct game (cached)."""
    out = df.copy()
    tg = pd.read_parquet(team_game_path,
                         columns=["game_id", "team_id", "is_home", "home_team_id"])
    tm = pd.read_parquet(team_map_path, columns=["team_id", "tricode"])
    tri = {int(r.team_id): str(r.tricode) for r in tm.itertuples(index=False)}
    pm = pd.read_parquet(person_map_path, columns=["person_id", "full_name"])
    full = {int(r.person_id): str(r.full_name) for r in pm.itertuples(index=False)}

    home_tri: Dict[int, str] = {}
    away_tri: Dict[int, str] = {}
    for r in tg.itertuples(index=False):
        gid = int(r.game_id)
        if bool(r.is_home):
            home_tri[gid] = tri.get(int(r.team_id), "")
        else:
            away_tri[gid] = tri.get(int(r.team_id), "")

    cache: Dict[Tuple[str, str, str], Dict[str, Dict[str, str]]] = {}
    statuses = []
    for r in out.itertuples(index=False):
        gid = int(r.game_id)
        key = (str(r.game_date)[:10], away_tri.get(gid, ""), home_tri.get(gid, ""))
        if key not in cache:
            cache[key] = load_game_report(*key)[0] if key[1] and key[2] else {}
        team_map_status = cache[key].get(tri.get(int(r.team_id), ""), {})
        statuses.append(team_map_status.get(norm_name(full.get(int(r.person_id), ""))))
    out["pregame_status"] = statuses
    return out
