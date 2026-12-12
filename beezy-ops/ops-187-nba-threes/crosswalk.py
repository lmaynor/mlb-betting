"""BP -> ESPN (hoopR) player-ID crosswalk for OPS-187 / MOD-43, v2: registry-wired.

v1 built the crosswalk from bespoke per-game name matching. v2 (Dec 11,
2026, MOD-42..47 Neon fix program ITEM 1) resolves every BettingPros name
through the canonical player registry (~/workspace/beezy/player-registry/,
registry v1) FIRST — a static player-level map built from pre-freeze masters
(hoopR box-score player set union the ESPN players_xwalk). The candidate is
then corroborated by banked evidence, never guessed:

  * game evidence: the hoopR box score for a panel game_id contains the
    candidate athlete (name_key equality under the registry normalization —
    this is what now finds R.J. Hampton, whose BP form 'RJ Hampton Jr.'
    defeated v1's normalization), or
  * joined-panel corroboration: the modeling cache's joined panel pairs
    this BP ID with exactly this ESPN ID. This route is what keeps priced
    DNP / 0-minute players in the denominator: a player with a pre-game
    line and no box-score appearance on his panel games is matched on
    registry + joined-panel agreement, recorded as such, NOT dropped.

A disagreement between the registry candidate and the joined panel is
contested and dropped. An unresolvable name is dropped and recorded.

Artifact: crosswalk_bp_to_espn.parquet (bp_player_id, espn_athlete_id,
player_name, n_dates_voted, joined_native_id, match_method, match_basis,
status, detail).
"""
import glob
import os
import sys

import pandas as pd

REGISTRY_DIR = os.path.expanduser("~/workspace/beezy/player-registry")
REGISTRY_PATH = os.path.join(REGISTRY_DIR, "registry_v1.parquet")
if REGISTRY_DIR not in sys.path:
    sys.path.insert(0, REGISTRY_DIR)
from registry import Registry, name_key  # noqa: E402

import config  # noqa: E402


def build_crosswalk(panel, bp_path, box_dir, joined_path,
                    registry_path=REGISTRY_PATH):
    reg = Registry.load(registry_path)
    bp = pd.read_parquet(bp_path, columns=["player_id", "player"])
    bp_name = bp.groupby("player_id")["player"].agg(
        lambda s: s.mode().iloc[0]).to_dict()

    frames = []
    for f in sorted(glob.glob(os.path.join(box_dir, "*.parquet"))):
        b = pd.read_parquet(f, columns=["game_id", "athlete_id",
                                        "athlete_display_name",
                                        "team_abbreviation"])
        frames.append(b)
    box = pd.concat(frames, ignore_index=True).dropna(subset=["athlete_id"])
    box = box.drop_duplicates(["game_id", "athlete_id"])
    box["nname"] = box["athlete_display_name"].map(name_key)
    game_names = {}
    for r in box.itertuples():
        game_names.setdefault((r.game_id, r.nname), []).append(
            (int(r.athlete_id), r.team_abbreviation))

    joined = pd.read_parquet(joined_path, columns=["bp_player_id", "native_id"])
    joined_map = (joined.dropna(subset=["native_id"])
                        .groupby("bp_player_id")["native_id"]
                        .agg(lambda s: set(int(x) for x in s)).to_dict())

    rows = []
    for bp_id in sorted(panel["player_id"].unique()):
        name = bp_name.get(bp_id)
        cand, method, reason = reg.resolve("NBA", name)
        jset = joined_map.get(bp_id, set())
        jid = next(iter(jset)) if len(jset) == 1 else None
        base = {"bp_player_id": int(bp_id), "player_name": name,
                "joined_native_id": jid, "match_method": method}
        if cand is None:
            rows.append({**base, "espn_athlete_id": None, "n_dates_voted": 0,
                         "match_basis": None,
                         "status": ("ambiguous_dropped" if reason.startswith("ambiguous")
                                    else "unmatched_dropped"),
                         "detail": f"registry: {reason}"})
            continue
        aid = int(cand.source_id)
        if jid is not None and jid != aid:
            rows.append({**base, "espn_athlete_id": None, "n_dates_voted": 0,
                         "match_basis": None, "status": "contested_dropped",
                         "detail": f"registry says {aid}, joined panel "
                                   f"native_id says {jid}"})
            continue
        # game evidence under the registry normalization
        votes, ambig = 0, 0
        sub = panel[panel["player_id"] == bp_id]
        for r in sub.itertuples():
            cands = game_names.get((r.game_id, name_key(name)), [])
            ids = [a for a, _t in cands]
            if aid in ids and len(ids) == 1:
                votes += 1
            elif aid in ids:
                keep = [a for a, team in cands
                        if team == getattr(r, "shard_team", None)]
                if keep == [aid]:
                    votes += 1
                else:
                    ambig += 1
        if votes and not ambig:
            basis = "game_box_evidence"
            detail = (f"registry {method} resolution; box-score evidence on "
                      f"{votes} panel games; joined panel agrees or is silent")
        elif jid == aid:
            basis = "registry_plus_joined_panel"
            detail = ("registry resolution corroborated by joined panel "
                      "native_id; no unambiguous box-score appearance on panel "
                      "games (priced DNP/0-minute rows retained, not dropped)")
        else:
            rows.append({**base, "espn_athlete_id": None, "n_dates_voted": 0,
                         "match_basis": None, "status": "unmatched_dropped",
                         "detail": f"registry resolved to {aid} but neither game "
                                   f"evidence (votes={votes}, ambig={ambig}) nor "
                                   f"joined panel corroborates"})
            continue
        rows.append({**base, "espn_athlete_id": aid,
                     "n_dates_voted": int(votes), "match_basis": basis,
                     "status": "matched", "detail": detail})
    xw = pd.DataFrame(rows)
    matched = xw[xw["status"] == "matched"]
    if matched["espn_athlete_id"].duplicated().any():
        bad = matched.loc[matched["espn_athlete_id"].duplicated(keep=False),
                          "espn_athlete_id"].unique()
        raise ValueError(f"crosswalk conflict: ESPN IDs claimed by >1 BP ID: {bad}")
    return xw


def load_mapping(path):
    xw = pd.read_parquet(path)
    m = xw[xw["status"] == "matched"]
    return dict(zip(m["bp_player_id"].astype(int),
                    m["espn_athlete_id"].astype(int)))


def load_espn_to_bp(path):
    return {v: k for k, v in load_mapping(path).items()}


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    panel = pd.read_parquet(os.path.expanduser(
        "~/workspace/beezy/mod-43-nba-threes/data/panel_threes.parquet"))
    xw = build_crosswalk(panel, os.path.expanduser(config.BP_THREES),
                         os.path.expanduser(config.BOX_DIR),
                         os.path.expanduser(config.JOINED_THREES))
    outs = [os.path.join(here, "outputs", "crosswalk_bp_to_espn.parquet"),
            os.path.expanduser("~/workspace/beezy/mod-43-nba-threes/data/"
                               "crosswalk_bp_to_espn.parquet")]
    for out in outs:
        os.makedirs(os.path.dirname(out), exist_ok=True)
        xw.to_parquet(out, index=False)
        print("wrote", out)
    print(xw["status"].value_counts().to_string())
    print(xw[xw["status"] != "matched"].to_string())
    print(xw[xw["bp_player_id"] == 5282].to_string())
