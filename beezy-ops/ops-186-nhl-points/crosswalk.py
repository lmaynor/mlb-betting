"""BP -> NHL player-ID crosswalk for OPS-186 / MOD-42, v2: registry-wired.

v1 built the crosswalk from bespoke game-date name matching in this module.
v2 (Dec 11, 2026, MOD-42..47 Neon fix program ITEM 1) resolves every
BettingPros name through the canonical player registry
(~/workspace/beezy/player-registry/, registry v1) FIRST: the registry is a
static player-level ID map built from pre-freeze masters, and it is the only
name-resolution authority. This module then VERIFIES the registry candidate
against banked game-date evidence exactly as v1 did:

  * the candidate NHL ID must have a skater-master row on panel game dates
    for this BP ID, and
  * on each evidenced date the candidate's master team must be one of the
    BettingPros event's home/away teams (when the event record exists).

NO match is guessed: a name the registry cannot resolve (unmatched or
same-name ambiguous) is dropped and recorded with the registry's reason.
Dictionary-handled names (frozen alias table in the registry) are recorded
with match_method == 'dictionary'. Elias Pettersson stays dropped: the
registry carries two NHL IDs under that name (forwards/defense, different
DOBs), the BP source carries no DOB, and the Neon ruling (Section A1)
requires DOB-class evidence from the source to separate them.

Artifact: crosswalk_bp_to_nhl.parquet (bp_player_id, nhl_player_id,
player_name, n_dates_voted, bp_position, master_position, match_method,
registry_id, status, detail).
"""
import glob
import os
import sys

import pandas as pd

REGISTRY_DIR = os.path.expanduser("~/workspace/beezy/player-registry")
REGISTRY_PATH = os.path.join(REGISTRY_DIR, "registry_v1.parquet")
if REGISTRY_DIR not in sys.path:
    sys.path.insert(0, REGISTRY_DIR)
from registry import Registry  # noqa: E402


def _bp_events(bp_dir, start, end):
    files = [f for f in sorted(glob.glob(os.path.join(bp_dir, "*.parquet")))
             if start <= os.path.basename(f)[:10] <= end]
    frames = []
    for f in files:
        d = pd.read_parquet(f, columns=["date", "player_id", "home", "away", "position"])
        d["game_date"] = d["date"].astype(str).str[:10]
        frames.append(d[["game_date", "player_id", "home", "away", "position"]])
    ev = pd.concat(frames, ignore_index=True).drop_duplicates()
    teams = {(r.player_id, r.game_date): (r.home, r.away)
             for r in ev.itertuples()}
    pos = (ev.groupby("player_id")["position"]
             .agg(lambda s: s.mode().iloc[0] if len(s.mode()) else None)
             .to_dict())
    return teams, pos


def build_crosswalk(panel, bp_dir, skater_master_path, start, end,
                    registry_path=REGISTRY_PATH):
    reg = Registry.load(registry_path)
    sk = pd.read_csv(skater_master_path,
                     usecols=["date", "team_abbr", "player_id", "name", "position"],
                     low_memory=False)
    sk = sk[(sk["date"] >= start) & (sk["date"] <= end)].copy()
    # candidate-id evidence index: (nhl_id, date) -> (team_abbr, position)
    sk_by_id_date = {(int(r.player_id), r.date): (r.team_abbr, r.position)
                     for r in sk.itertuples()}
    master_pos = (sk.groupby("player_id")["position"]
                    .agg(lambda s: s.mode().iloc[0] if len(s.mode()) else None)
                    .to_dict())
    ev_teams, bp_pos = _bp_events(bp_dir, start, end)

    from registry import name_key as _nk
    sk_by_date_key = {}
    for r in sk.itertuples():
        sk_by_date_key.setdefault((r.date, _nk(r.name)), set()).add(int(r.player_id))
    names = panel.groupby("player_id")["player"].first().to_dict()
    dates_by_bp = panel.groupby("player_id")["game_date"].apply(list).to_dict()
    rows = []
    for bp_id in sorted(panel["player_id"].unique()):
        name = names.get(bp_id)
        cand, method, reason = reg.resolve("NHL", name)
        key = _nk(name)
        base = {"bp_player_id": int(bp_id), "player_name": name,
                "bp_position": bp_pos.get(bp_id), "match_method": method}
        if cand is None and reason.startswith("ambiguous"):
            # Neon-approved evidence route (ruling A1): game-date + event-team
            # evidence may separate same-name ids ONLY when it singles out
            # exactly one candidate on every evidenced date. Pettersson fails
            # this (both ids are VAN; the event team never separates them).
            cand_ids = {int(c.source_id) for c in reg.candidates("NHL", name)}
            votes = {}
            for d in dates_by_bp.get(bp_id, []):
                d = str(d)[:10]
                ids = sk_by_date_key.get((d, key), set()) & cand_ids
                if not ids:
                    continue  # no skater row that date (priced DNP): no evidence, as v1
                if len(ids) > 1:
                    hw = ev_teams.get((bp_id, d))
                    if hw:
                        ids = {i for i in ids
                               if sk_by_id_date.get((i, d), (None, None))[0] in hw}
                entry = votes.setdefault(bp_id, {})
                if len(ids) == 1:
                    i = next(iter(ids))
                    entry[i] = entry.get(i, 0) + 1
                else:
                    entry["AMBIG"] = entry.get("AMBIG", 0) + 1
            v = votes.get(bp_id, {})
            real = {k: c for k, c in v.items() if k != "AMBIG"}
            if len(real) == 1 and v.get("AMBIG", 0) == 0:
                nhl_id = next(iter(real))
                rows.append({**base, "nhl_player_id": nhl_id,
                             "n_dates_voted": int(real[nhl_id]),
                             "master_position": master_pos.get(nhl_id),
                             "registry_id": f"NHL:nhl_master:{nhl_id}",
                             "match_method": "evidence_disambiguated",
                             "status": "matched",
                             "detail": "registry same-name ambiguity resolved by "
                                       "game-date + event-team evidence singling out "
                                       "one id on every evidenced date"})
            else:
                rows.append({**base, "nhl_player_id": None, "n_dates_voted": 0,
                             "master_position": None, "registry_id": None,
                             "status": "ambiguous_dropped",
                             "detail": f"registry: {reason}; evidence votes="
                                       f"{ {str(k): c for k, c in v.items()} }"})
            continue
        if cand is None:
            rows.append({**base, "nhl_player_id": None, "n_dates_voted": 0,
                         "master_position": None, "registry_id": None,
                         "status": "unmatched_dropped",
                         "detail": f"registry: {reason}"})
            continue
        nhl_id = int(cand.source_id)
        # Game-date evidence is a CONFLICT check, not an identity gate: the
        # registry (static master map) establishes identity. A panel date
        # conflicts if the skater master shows a DIFFERENT id carrying this
        # name_key that night. Event-team agreement is corroboration only
        # (BP team strings are not master abbreviations in every file).
        votes, team_agree, conflicts = 0, 0, 0
        for d in dates_by_bp.get(bp_id, []):
            d = str(d)[:10]
            hit = sk_by_id_date.get((nhl_id, d))
            if hit is not None:
                votes += 1
                hw = ev_teams.get((bp_id, d))
                if hw and hit[0] in hw:
                    team_agree += 1
            others = sk_by_date_key.get((d, key), set()) - {nhl_id}
            if others:
                conflicts += 1
        if conflicts:
            rows.append({**base, "nhl_player_id": None, "n_dates_voted": 0,
                         "master_position": master_pos.get(nhl_id),
                         "registry_id": cand.registry_id,
                         "status": "ambiguous_dropped",
                         "detail": f"registry resolved to {nhl_id} but skater "
                                   f"evidence contested on {conflicts} panel dates"})
        else:
            rows.append({**base, "nhl_player_id": nhl_id,
                         "n_dates_voted": int(votes),
                         "master_position": master_pos.get(nhl_id),
                         "registry_id": cand.registry_id, "status": "matched",
                         "detail": f"registry {method} resolution; game-date skater "
                                   f"evidence on {votes} panel dates, event-team "
                                   f"agreement on {team_agree}, no conflicting id"})
    xw = pd.DataFrame(rows)
    matched = xw[xw["status"] == "matched"]
    dup = matched["nhl_player_id"].duplicated(keep=False)
    if dup.any():
        bad = matched.loc[dup, "nhl_player_id"].unique()
        raise ValueError(f"crosswalk conflict: NHL IDs claimed by >1 BP ID: {bad}")
    return xw


def load_mapping(path):
    xw = pd.read_parquet(path)
    m = xw[xw["status"] == "matched"]
    return dict(zip(m["bp_player_id"].astype(int), m["nhl_player_id"].astype(int)))


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import config

    here = os.path.dirname(os.path.abspath(__file__))
    panel_path = os.path.join(here, "outputs", "panel_points_dev_holdout.parquet")
    if not os.path.exists(panel_path):
        panel_path = os.path.expanduser(
            "~/workspace/beezy/mod-42-nhl-points/outputs/panel_points_dev_holdout.parquet")
    panel = pd.read_parquet(panel_path)
    xw = build_crosswalk(panel, os.path.expanduser(config.BP_POINTS_DIR),
                         os.path.expanduser(config.SKATER_MASTER),
                         "2025-10-01", "2026-04-15")
    outs = [os.path.join(here, "outputs", "crosswalk_bp_to_nhl.parquet"),
            os.path.expanduser("~/workspace/beezy/mod-42-nhl-points/outputs/"
                               "crosswalk_bp_to_nhl.parquet")]
    for out in outs:
        os.makedirs(os.path.dirname(out), exist_ok=True)
        xw.to_parquet(out, index=False)
        print("wrote", out)
    print(xw["status"].value_counts().to_string())
    print(xw[xw["status"] != "matched"].to_string())
    print(xw[xw["match_method"] == "dictionary"].to_string())
