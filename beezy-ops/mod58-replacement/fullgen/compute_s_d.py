#!/usr/bin/env python3
"""MOD-58 replacement: exact s_D computation per Preregistration Amendment 1
(2026-12-21), section 4-5, from the frozen candidate OOF artifact and the
generated frozen-FULL predictions.

Usage:
  python compute_s_d.py RESULTS_JSON FULL_PREDS_CSV MANIFEST_KEYS_CSV GAMES_JSONL OUT_JSON

Definitions (no improvisation):
- E = the frozen artifact's OOF rows: 5,328 events in 222 games, 24 per game.
  Candidate probabilities are the artifact's calibrated p_gam_cal, as stored.
- y is validated against games.jsonl (home win) for every E game.
- Loss: natural-log Bernoulli, l(y,p) = -ln(p) if y=1 else -log1p(-p).
  NO clipping. A zero-mass probability on the observed outcome (p=0 with y=1,
  or p=1 with y=0, for either model) makes the loss infinite: the run then
  reports s_D as nonfinite and produces NO valid count (Amendment 1 section 5).
- D_g = (1/24) * sum over E_g of [l(y, p_C) - l(y, p_F)], summed with math.fsum.
- s_D = sample SD of the 222 D_g with denominator 221.
- Q = (2.8016 * s_D / 0.0005)^2 from the unrounded s_D; N_raw = ceil(Q).
  N_raw <= 4000 -> N = max(100, N_raw), gate ACTIVE.
  N_raw >  4000 -> N = 4000 recorded, gate UNDERPOWERED / INACTIVE.
Also reports fit_dev.py's clipped per-game computation on the same inputs
(numpy, clip [1e-8, 1-1e-8]) for comparison only.
"""
from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

import numpy as np


def loss(y: float, p: float) -> float:
    if y == 1.0:
        return -math.log(p)
    return -math.log1p(-p)


def main(argv: list[str]) -> int:
    results_path, full_csv, keys_csv, games_path, out_path = (Path(a) for a in argv)

    results = json.loads(results_path.read_text())
    oof = results["oof"]
    games = {g["game_id"]: g for l in open(games_path) if l.strip()
             for g in [json.loads(l)]}

    # ---- E from the frozen candidate artifact
    cand: dict[tuple[str, int], dict] = {}
    for r in oof:
        key = (str(r["game_id"]), int(r["event_index"]))
        if key in cand:
            print(f"FAIL: duplicate OOF key {key}")
            return 2
        cand[key] = {"y": float(r["y"]), "p_cal": float(r["p_gam_cal"])}
    games_e = sorted({g for g, _ in cand})
    if len(cand) != 5328 or len(games_e) != 222:
        print(f"FAIL: E has {len(cand)} events / {len(games_e)} games, expected 5328 / 222")
        return 2
    per_game_count: dict[str, int] = {}
    for g, _ in cand:
        per_game_count[g] = per_game_count.get(g, 0) + 1
    if any(v != 24 for v in per_game_count.values()):
        print("FAIL: some E game does not have exactly 24 events")
        return 2
    # ---- target orientation validation against games.jsonl
    for g in games_e:
        rec = games.get(g)
        if rec is None:
            print(f"FAIL: E game {g} missing from games.jsonl")
            return 2
        y_true = 1.0 if int(rec["home_score"]) > int(rec["away_score"]) else 0.0
        for (gg, _ei), row in cand.items():
            if gg == g and row["y"] != y_true:
                print(f"FAIL: y mismatch in frozen artifact for game {g}")
                return 2

    # ---- manifest key mapping (game_id, event_index) -> sequence
    key_map: dict[tuple[str, int], int] = {}
    with open(keys_csv, newline="") as f:
        for row in csv.DictReader(f):
            key_map[(row["game_id"], int(row["event_index"]))] = int(row["sequence"])
    if len(key_map) != 7104:
        print(f"FAIL: manifest keys {len(key_map)} != 7104")
        return 2

    # ---- FULL predictions
    full: dict[tuple[str, int], float] = {}
    with open(full_csv, newline="") as f:
        rdr = csv.reader(f)
        header = next(rdr)
        if header != ["game_id", "sequence", "p_full"]:
            print(f"FAIL: unexpected full_preds header {header}")
            return 2
        for line in rdr:
            if not line:
                continue
            gid, seq_s, p_s = line
            key = (gid, int(seq_s))
            if key in full:
                print(f"FAIL: duplicate FULL key {key}")
                return 2
            p = float(p_s)
            if not (0.0 <= p <= 1.0) or p != p:
                print(f"FAIL: invalid p_full {p_s} for {key}")
                return 2
            full[key] = p
    if len(full) != 7104:
        print(f"FAIL: FULL predictions {len(full)} != 7104")
        return 2

    # ---- join E to FULL through the manifest mapping (complete, one-to-one)
    joined: dict[str, list[dict]] = {}
    for (gid, ei), row in cand.items():
        if (gid, ei) not in key_map:
            print(f"FAIL: OOF key {(gid, ei)} not in manifest keys")
            return 2
        seq = key_map[(gid, ei)]
        if (gid, seq) not in full:
            print(f"FAIL: no FULL prediction for {(gid, seq)}")
            return 2
        joined.setdefault(gid, []).append(
            {"y": row["y"], "p_c": row["p_cal"], "p_f": full[(gid, seq)],
             "event_index": ei, "sequence": seq})

    # ---- infinite-loss screen (no clipping, no exclusion)
    infinite = []
    for gid, rows in joined.items():
        for r in rows:
            for tag, p in (("candidate", r["p_c"]), ("full", r["p_f"])):
                if (r["y"] == 1.0 and p == 0.0) or (r["y"] == 0.0 and p == 1.0):
                    infinite.append({"game_id": gid, "event_index": r["event_index"],
                                     "sequence": r["sequence"], "model": tag,
                                     "y": r["y"], "p": p})
    base = {"n_events": len(cand), "n_games": len(games_e),
            "infinite_loss_events": infinite}
    if infinite:
        out = {**base, "s_D": None, "finite": False,
               "note": "zero-mass probability on the observed outcome; per Amendment 1 "
                       "sections 4-5 the loss is infinite, s_D is not finite, and no "
                       "valid count is produced. No clipping or exclusion applied."}
        out_path.write_text(json.dumps(out, indent=2))
        print(f"NONFINITE: {len(infinite)} infinite-loss events; no valid s_D")
        return 0

    # ---- exact paired computation (fsum, denominator 221)
    d_by_game: dict[str, float] = {}
    for gid in games_e:
        diffs = [loss(r["y"], r["p_c"]) - loss(r["y"], r["p_f"]) for r in joined[gid]]
        d_by_game[gid] = math.fsum(diffs) / 24.0
    d_vals = [d_by_game[g] for g in games_e]
    d_bar = math.fsum(d_vals) / len(d_vals)
    s_d = math.sqrt(math.fsum((d - d_bar) ** 2 for d in d_vals) / (len(d_vals) - 1))
    q = (2.8016 * s_d / 0.0005) ** 2
    n_raw = math.ceil(q)
    if n_raw <= 4000:
        n_final, gate = max(100, n_raw), "ACTIVE"
    else:
        n_final, gate = 4000, "UNDERPOWERED_INACTIVE"

    # ---- comparison only: fit_dev.py's clipped numpy computation
    def pg_ll(rows, key):
        y = np.array([r["y"] for r in rows])
        p = np.clip(np.array([r[key] for r in rows], float), 1e-8, 1 - 1e-8)
        ll = -(y * np.log(p) + (1 - y) * np.log1p(-p))
        return float(np.mean(ll))

    d_clip = np.array([pg_ll(joined[g], "p_c") - pg_ll(joined[g], "p_f") for g in games_e])
    s_d_clipped = float(d_clip.std(ddof=1))

    out = {**base, "finite": True, "s_D": s_d, "mean_D": d_bar,
           "Q": q, "N_raw": n_raw, "N": n_final, "gate_status": gate,
           "s_D_fitdev_clipped_comparison": s_d_clipped,
           "abs_diff_vs_clipped": abs(s_d - s_d_clipped),
           "D_g": {g: d_by_game[g] for g in games_e}}
    out_path.write_text(json.dumps(out, indent=2))
    print(f"s_D={s_d:.10f} mean_D={d_bar:.6f} N_raw={n_raw} N={n_final} gate={gate} "
          f"clipped_comparison={s_d_clipped:.10f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
