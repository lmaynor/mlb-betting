"""Spike-method case set: absence spells walked on the TEAM game calendar (the method in
minutes-restriction-unders-spike-2026-11-11.md, section 2), because the module's shipped
build_case_set walks only the player's own box-score rows and therefore misses every
UNLISTED absence (ESPN omits injured players from the box entirely -- e.g. Kawhi Leonard
has ZERO did_not_play rows in five seasons of banked box scores, so the shipped builder
emits no case for his verified Jan 2025 return).

Rules kept identical to the shipped builder where they exist: played = module _played_mask;
baseline = mean minutes over the prior 8 played games (module BASELINE_GAMES), required
>= 18.0; missed >= 4 team games; a spell is excluded only when every DNP reason recorded
inside it is non-injury per the module's _NON_INJURY_REASONS (no rows at all = UNLISTED =
kept, as in both the spike and the shipped builder). Spells are walked per player-team
stint (spike: "for each player-team stint, walk the team's game calendar").
"""
import json
import sys
from collections import Counter
from dataclasses import asdict

sys.path.insert(0, "/home/hatch/workspace/mlb-betting-rotowire-fix")

import pandas as pd

from nba.data import rotowire_archive as rw

EV = "/home/hatch/workspace/beezy/rotowire-fix-evidence"
frame = pd.read_parquet(f"{EV}/boxscores/player_boxscores_2022_2026.parquet")
frame["game_date"] = pd.to_datetime(frame["game_date"]).dt.date
frame["played_flag"] = rw._played_mask(frame)

# team calendars from the frame itself: distinct (team, game_id, date)
cal = (frame[["team_abbreviation", "game_id", "game_date"]]
       .drop_duplicates().sort_values("game_date"))
calendars = {team: list(zip(g["game_date"], g["game_id"]))
             for team, g in cal.groupby("team_abbreviation")}

# DNP reasons by (player, game_id)
dnp = frame[~frame["played_flag"]]
reasons_by_pg = {}
for (name, gid), g in dnp.groupby(["athlete_display_name", "game_id"]):
    rs = [str(r).strip() for r in g["reason"].dropna() if str(r).strip()]
    if rs:
        reasons_by_pg[(name, gid)] = rs

played = frame[frame["played_flag"]].sort_values(["athlete_display_name", "game_date"])
cases = []
for name, g in played.groupby("athlete_display_name", sort=False):
    rows = list(g.itertuples(index=False))
    cols = list(g.columns)

    def _get(row, col, _cols=cols):
        return getattr(row, col) if col in _cols else None

    prior_minutes = []  # global per-player played-minutes history (module semantics)
    for idx, row in enumerate(rows):
        m = _get(row, "minutes")
        if idx > 0:
            prev = rows[idx - 1]
            team = _get(row, "team_abbreviation")
            if team and team == _get(prev, "team_abbreviation"):
                lo, hi = _get(prev, "game_date"), _get(row, "game_date")
                missed_games = [(d, gid) for (d, gid) in calendars.get(team, []) if lo < d < hi]
                if len(missed_games) >= 1 and len(prior_minutes) >= rw.BASELINE_GAMES:
                    baseline = float(pd.Series(prior_minutes[-rw.BASELINE_GAMES:]).mean())
                    reasons = []
                    for _, gid in missed_games:
                        reasons.extend(reasons_by_pg.get((name, gid), []))
                    injury_spell = (not reasons) or any(
                        not any(k in r.upper() for k in rw._NON_INJURY_REASONS) for r in reasons)
                    if (len(missed_games) >= rw.DEFAULT_MIN_MISSED
                            and baseline >= rw.DEFAULT_MIN_BASELINE and injury_spell):
                        cases.append(rw.ReturnCase(
                            player=str(name),
                            athlete_id=int(_get(row, "athlete_id")) if _get(row, "athlete_id") is not None
                            and not pd.isna(_get(row, "athlete_id")) else None,
                            team=str(team), season=int(_get(row, "season")),
                            return_date=_get(row, "game_date").isoformat(),
                            spell_start=missed_games[0][0].isoformat(),
                            spell_end=missed_games[-1][0].isoformat(),
                            missed=len(missed_games), baseline_minutes=round(baseline, 2),
                            return_minutes=float(m) if m is not None and not pd.isna(m) else None,
                            reasons=sorted(set(reasons))))
        if m is not None and not pd.isna(m):
            prior_minutes.append(float(m))

rows_out = [asdict(c) for c in cases]
players = sorted({c.player for c in cases})
module_cases = json.load(open(f"{EV}/cases.json"))
module_keys = {(c["player"], c["return_date"]) for c in module_cases}
gap_keys = {(c.player, c.return_date) for c in cases}
stats = {
    "method": "team-calendar spells (spike section 2), module thresholds missed>=4 / prior-8 baseline>=18",
    "cases": len(cases),
    "distinct_players": len(players),
    "cases_by_season": dict(sorted(Counter(str(c.season) for c in cases).items())),
    "return_date_span": [min(c.return_date for c in cases), max(c.return_date for c in cases)],
    "missed_min": min(c.missed for c in cases), "baseline_min": min(c.baseline_minutes for c in cases),
    "unlisted_cases_no_reasons": sum(1 for c in cases if not c.reasons),
    "seed_cases": {n: sorted(c.return_date for c in cases if c.player == n)
                   for n in ("Joel Embiid", "Kawhi Leonard", "Paolo Banchero")},
    "module_built_cases": len(module_cases),
    "overlap_with_module_cases": len(gap_keys & module_keys),
    "module_cases_not_in_gap_set": len(module_keys - gap_keys),
}
with open(f"{EV}/cases_gap.json", "w") as fh:
    json.dump(rows_out, fh, indent=1, default=str)
with open(f"{EV}/case_players_gap.json", "w") as fh:
    json.dump(players, fh, indent=1)
with open(f"{EV}/gap_case_stats.json", "w") as fh:
    json.dump(stats, fh, indent=1)
print(json.dumps(stats, indent=1))
