"""D1 pre-flight for the MOD-68 grade run (read-only, no predictions, no grade).

Checks that the staged input directory is byte-identical to what was read from
GCS on Dec 28, 2026 (sha256), that the counts the grade run depends on match,
and replays ONLY the input guards of mod68_bootstrap.py (aggregation plus the
three exclusion counters). It never builds states, never predicts, never
computes an error against the variant.

Usage (desktop, PowerShell, from the work dir):
  python d1_mod68_preflight.py --inputs inputs --bootstrap mod68_bootstrap.py

Exit code 0 = PASS, 1 = any check failed. ASCII only.
"""
import argparse
import hashlib
import importlib.util
import json
import os
import sys

EXPECTED_SHA256 = {
    "grading_frame.parquet":
        "3f64156b8f132e1df2308112503df5f46fe2d8b2a22396425c2ab4703011b198",
    "team_game.parquet":
        "d6d754122b1125d522654e7ffa933e7bc26c4e96574096ef9fee44be14815737",
    "vault_game_ids.json":
        "bed69f3e50df44f7e55ad85445b48dc54d4e9ee79804e23049265cc496f34a5c",
    "possessions/season=2022-23/season_type=regular_season/data.parquet":
        "9d7828a23fad88e4c6333db214e7965e1a45265704fdf026017b2397d85c363a",
    "possessions/season=2023-24/season_type=regular_season/data.parquet":
        "0293fc8ac0e1d4c439ca26072921f330717b8b5fee97c2adb0aa4f8b4075d41a",
    "possessions/season=2024-25/season_type=regular_season/data.parquet":
        "3d78fc5961e90832bca2452c32e471b50b18a2ddfe0a43fcfd47286cc061009a",
    "possessions/season=2025-26/season_type=regular_season/data.parquet":
        "8426183e3b8be5b2705fdfff83217262f177918e85d5be80bd690309390d6523",
}
BOOTSTRAP_SHA256 = (
    "00835108325dddc72c34b3e24566591703137977d25158828afbddc14145e9aa")
BOOTSTRAP_BYTES = 17704

EXPECT = {
    "frame_regular_season_rows": 3688,
    "frame_by_season": {"2022-23": 1228, "2023-24": 1229,
                        "2024-25": 1230, "2025-26": 1},
    "frame_ot_games": 196,
    "vault_ids": 1314,
    "vault_in_frame": 0,
    "reg_team_games": 9840,
    "possession_rows": 981387,
    "possession_games": 4920,
    "excluded": {"no_poss": 0, "reg_mismatch": 0, "ot_tie_fail": 0},
    "kept": 3688,
    # non-vault regular-season games in team_game.parquet that are absent from
    # the frame (2022-23 to 2024-25 only); these are the 3 games whose first
    # period>=5 possession opens untied in the bank (found Dec 28 by running
    # the A2 validator's P6_REG_TIE check on the staged bank).
    "frame_absent_non_vault": [22200356, 22200749, 22300752],
}

FAILS = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + (" | " + str(detail)
                                                   if detail else ""))
    if not ok:
        FAILS.append(name)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", required=True)
    ap.add_argument("--bootstrap", required=True)
    a = ap.parse_args()

    import numpy as np
    import pandas as pd
    import pyarrow
    print("versions: python", sys.version.split()[0], "pandas",
          pd.__version__, "numpy", np.__version__, "pyarrow",
          pyarrow.__version__)

    check("bootstrap exists", os.path.exists(a.bootstrap))
    check("bootstrap size", os.path.getsize(a.bootstrap) == BOOTSTRAP_BYTES,
          os.path.getsize(a.bootstrap))
    check("bootstrap sha256", sha256(a.bootstrap) == BOOTSTRAP_SHA256)
    for rel, want in EXPECTED_SHA256.items():
        p = os.path.join(a.inputs, *rel.split("/"))
        ok = os.path.exists(p) and sha256(p) == want
        check("input sha256 " + rel, ok)
    if FAILS:
        print("STOP: files missing or changed; counts below not trusted")
        return 1

    fr = pd.read_parquet(os.path.join(a.inputs, "grading_frame.parquet"))
    fr = fr[fr["season_type"] == "regular_season"]
    check("frame regular-season rows",
          len(fr) == EXPECT["frame_regular_season_rows"], len(fr))
    check("frame by season",
          fr.groupby("season").size().to_dict() == EXPECT["frame_by_season"],
          fr.groupby("season").size().to_dict())
    check("frame OT games", int((fr["n_periods"] > 4).sum())
          == EXPECT["frame_ot_games"], int((fr["n_periods"] > 4).sum()))
    vault = json.load(open(os.path.join(a.inputs, "vault_game_ids.json")))
    check("vault id count", len(vault) == EXPECT["vault_ids"], len(vault))
    tg0 = pd.read_parquet(os.path.join(a.inputs, "team_game.parquet"))
    inter = len(set(fr["game_id"]) & set(vault))
    check("vault games in frame", inter == EXPECT["vault_in_frame"], inter)

    reg_games = tg0[(tg0["season_type"] == "regular_season")
                    & (tg0["is_home"] == 1)]
    absent = sorted(set(reg_games[reg_games["season"].isin(
        ["2022-23", "2023-24", "2024-25"])]["game_id"])
        - set(fr["game_id"]) - set(vault))
    check("non-vault regular-season games absent from frame",
          absent == EXPECT["frame_absent_non_vault"], absent)

    spec = importlib.util.spec_from_file_location("m68", a.bootstrap)
    m68 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m68)  # defines functions only; main() not run
    pdir = os.path.join(a.inputs, "possessions")
    tg = pd.read_parquet(os.path.join(a.inputs, "team_game.parquet"))
    reg = m68.aggregate_regulation(pdir, tg)
    check("regulation team-games", len(reg) == EXPECT["reg_team_games"],
          len(reg))
    rm = {(r.game_id, r.team_id): (r.reg_poss, r.reg_pts)
          for r in reg.itertuples()}
    ex = {"no_poss": 0, "reg_mismatch": 0, "ot_tie_fail": 0}
    kept = 0
    for g in fr.itertuples():
        h = rm.get((g.game_id, g.home_team_id))
        aw = rm.get((g.game_id, g.away_team_id))
        if h is None or aw is None:
            ex["no_poss"] += 1
            continue
        if h[1] + aw[1] != g.reg_total:
            ex["reg_mismatch"] += 1
            continue
        if g.n_periods > 4 and h[1] - aw[1] != 0:
            ex["ot_tie_fail"] += 1
            continue
        kept += 1
    check("guard exclusions", ex == EXPECT["excluded"], ex)
    check("games passing guards", kept == EXPECT["kept"], kept)
    print("NOTE: the walk-forward drops one more game (the first game has no"
          " league state), so the expected graded n is kept - 1 = "
          + str(kept - 1) + " (derived from the code, not run here).")
    print("PREFLIGHT " + ("FAIL: " + ", ".join(FAILS) if FAILS else "PASS"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
