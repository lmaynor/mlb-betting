#!/usr/bin/env python3
"""MOD-58 replacement: frozen-FULL (construction A) predictions on the replacement
probability manifest, per Astra ruling 2026-12-21 (MOD-58-SD-DEFINITION-ASTRA-2026-12-21)
and Preregistration Amendment 1 (MOD-58-REPLACEMENT-PREREG-AMENDMENT-1-2026-12-21).

Usage:
  python generate_full_manifest.py --manifest BUNDLE_DIR --config ablation_config.json \
      --output full_preds.csv [--work-dir DIR] [--only-games gid,gid]

BUNDLE_DIR holds games.jsonl, plays.jsonl and raw/<date>/<game_id>.json (the
nba-pbp-2026-27 layout the original fit consumed). The probability manifest is
re-materialized deterministically with the frozen fit's own code
(fit_dev.build_manifests over pbp.reconstruct_game_states states) and must
reproduce exactly 7,104 events over 296 dev games, 24 per game.

FULL is construction A only: the frozen v4abl config (SHA-256 pinned below),
engine5.simulate5 over the minutes-integrated priors (M4 pass construction from
ablation.py: state_att = integrated.attach_lineups, m1_pr =
integrated.minutes_weighted_priors with the player block), cand =
{regime_x, pace_mod, game_fx, rev} taken from the config's components,
a_gated disabled, no temperature, exactly 10,000 paths per state.

Seed contract (CRN, prescribed by the ruling; NOT the historical ablation
seed): per event, seed = first 8 bytes (big-endian, unsigned) of SHA-256 of the
ASCII JSON payload ["MOD58-REPLACEMENT-CRN-v1", game_id, sequence] serialized
with separators (",", ":") and ensure_ascii=True. The frozen engine's native
stream (numpy default_rng / PCG64) is initialized afresh per state with
SeedSequence(seed): the engine modules' key-derivation hook is bound to the
prescribed seed for the duration of each call. Engine files are not modified.
Execution is serial.

Output: per-game CSVs in the work dir (resume-safe: a complete 24-row game
file is skipped on rerun), then the combined CSV at --output with header
game_id,sequence,p_full, rows ordered by UTF-8 bytes of game_id then numerical
sequence, p_full serialized at binary64 round-trip precision. Also writes
manifest_keys.csv (game_id,event_index,sequence) and
generate_full_manifest.run.json (hashes, versions, counts) next to --output.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import sys
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
# fit_dev.py (frozen dev-fit script, hash-pinned below) ships alongside in the
# desktop bundle; on the VM it is found in the branch's desktop dir.
for _cand in (HERE / "fitcode", HERE):
    if (_cand / "fit_dev.py").exists():
        sys.path.insert(0, str(_cand))
        break
else:
    _vm_fit = Path("/home/hatch/workspace/mlb-betting-mod58-replacement/"
                   "beezy-ops/mod58-replacement/desktop/fit_dev.py")
    if _vm_fit.exists():
        sys.path.insert(0, str(_vm_fit.parent))

import numpy as np  # noqa: E402

import engine  # noqa: E402
import engine2  # noqa: E402
import engine3  # noqa: E402
import engine4  # noqa: E402
import engine5  # noqa: E402
import fit_dev  # noqa: E402
import integrated  # noqa: E402
import minutes  # noqa: E402
import pbp  # noqa: E402
import priors  # noqa: E402
import ablation  # noqa: E402

CONFIG_SHA256 = "582e8aea16fc9e3f2782eab6ac4f301240650019a50ca45d9e08bcfd57065a03"
FIT_DEV_SHA256 = "e51dd22ceffcb43d8707822cb2ef01631d127ac3d81bc5a7592c5adca1e8a787"
PBP_SHA256 = "ba854ea77874c8d003fba8c97703a66f3f8de0eaf39d7f377f5e9d3822dc1b38"
PRIORS_SHA256 = "b07d3e77d0fa43531f93c59a5e8738248112dfc464ac2f01041f915f3405d674"
GAMES_SHA256 = "8e855593ac5d9ca0469af1669329c9b7698253da27ec2012d6fc03a639b82e6d"
PLAYS_SHA256 = "941851f9214c8d59a5b08ebd72ddf75c57fdd45efe88775094bd08683a7ce8b3"
N_PATHS = 10000
DEV_MAX_DATE = "20261129"
EXPECTED_GAMES = 296
EXPECTED_EVENTS = 7104
EVENTS_PER_GAME = 24
SEED_TAG = "MOD58-REPLACEMENT-CRN-v1"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def prescribed_seed(game_id: str, sequence: int) -> int:
    payload = json.dumps(
        [SEED_TAG, game_id, sequence],
        ensure_ascii=True, separators=(",", ":"), allow_nan=False,
    ).encode("ascii")
    return int.from_bytes(hashlib.sha256(payload).digest()[:8], byteorder="big", signed=False)


class _SeedHolder:
    value: int = 0


def _patched_seed_sequence(key: Any) -> np.random.SeedSequence:
    return np.random.SeedSequence(_SeedHolder.value)


def install_seed_patch() -> None:
    for mod in (engine, engine2, engine3, engine4, engine5):
        mod._seed_sequence_from_key = _patched_seed_sequence


def fmt_p(p: float) -> str:
    return repr(float(p))


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True, type=Path)
    ap.add_argument("--config", required=True, type=Path)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--work-dir", type=Path, default=None)
    ap.add_argument("--only-games", type=str, default=None,
                    help="comma-separated game_ids (testing only; combined output is then partial)")
    args = ap.parse_args(argv)

    bundle = args.manifest
    work_dir = args.work_dir or args.output.parent / (args.output.name + ".games")
    work_dir.mkdir(parents=True, exist_ok=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    only = set(args.only_games.split(",")) if args.only_games else None

    # ---- pinned inputs: fail closed on any mismatch
    checks = {
        "config": (args.config, CONFIG_SHA256),
        "fit_dev.py": (Path(fit_dev.__file__), FIT_DEV_SHA256),
        "pbp.py": (Path(pbp.__file__), PBP_SHA256),
        "priors.py": (Path(priors.__file__), PRIORS_SHA256),
        "games.jsonl": (bundle / "games.jsonl", GAMES_SHA256),
        "plays.jsonl": (bundle / "plays.jsonl", PLAYS_SHA256),
    }
    hashes: dict[str, str] = {}
    for name, (path, want) in checks.items():
        got = sha256_file(path)
        hashes[name] = got
        if got != want:
            print(f"FAIL: {name} sha256 {got} != pinned {want}", flush=True)
            return 2
    cfg = json.loads(args.config.read_text())
    if cfg.get("version") != "mod58-live-nba-crn-v4abl" or int(cfg.get("n_paths", 0)) != N_PATHS:
        print("FAIL: config is not the frozen v4abl config at 10,000 paths", flush=True)
        return 2
    comp = cfg["components"]
    if float(comp["rev"]) != 0.20 or comp["a_gated"].get("enabled"):
        print("FAIL: config rev/a_gated do not match construction A", flush=True)
        return 2

    # ---- boxscore location adapter: the frozen minutes-training loop reads
    # minutes.load_boxscore via the module attribute with a VM-absolute default
    # raw dir; rebind it to the bundle's raw/ (data location only).
    raw_dir = bundle / "raw"
    _orig_load_boxscore = minutes.load_boxscore

    def _load_boxscore(game_id, date, **kw):
        kw.setdefault("raw_dir", raw_dir)
        return _orig_load_boxscore(game_id, date, **kw)

    minutes.load_boxscore = _load_boxscore

    # ---- load dev games / plays exactly as the frozen fit did
    games_raw = [json.loads(l) for l in open(bundle / "games.jsonl") if l.strip()]
    games = sorted([g for g in games_raw if str(g["date"]) <= DEV_MAX_DATE],
                   key=lambda g: (g["date"], g["game_id"]))
    if len(games) != EXPECTED_GAMES:
        print(f"FAIL: expected {EXPECTED_GAMES} dev games, got {len(games)}", flush=True)
        return 2
    gids = {g["game_id"] for g in games}
    plays_by_id: dict[str, list] = {g: [] for g in gids}
    for line in open(bundle / "plays.jsonl"):
        if not line.strip():
            continue
        p = json.loads(line)
        if p["game_id"] in gids and str(p["date"]) <= DEV_MAX_DATE:
            plays_by_id[p["game_id"]].append(p)

    # ---- re-materialize the probability manifest with the frozen fit's code
    states_by_id: dict[str, list[dict]] = {}
    obs_list: list[dict] = []
    for g in games:
        st, _ = pbp.reconstruct_game_states(g, plays_by_id[g["game_id"]])
        states_by_id[g["game_id"]] = st
        obs_list.append(priors.extract_game_observations(g, st))
    _decision, probability = fit_dev.build_manifests(states_by_id)
    if len(probability) != EXPECTED_EVENTS:
        print(f"FAIL: probability manifest has {len(probability)} events, expected {EXPECTED_EVENTS}",
              flush=True)
        return 2
    prob_by_game: dict[str, list[dict]] = {}
    for r in probability:
        prob_by_game.setdefault(r["game_id"], []).append(r)
    for gid, rows in prob_by_game.items():
        if len(rows) != EVENTS_PER_GAME:
            print(f"FAIL: game {gid} has {len(rows)} manifest events, expected {EVENTS_PER_GAME}",
                  flush=True)
            return 2
    keys_path = args.output.parent / "manifest_keys.csv"
    with open(keys_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["game_id", "event_index", "sequence"])
        for r in sorted(probability,
                        key=lambda r: (r["game_id"].encode("utf-8"), int(r["event_index"]))):
            w.writerow([r["game_id"], int(r["event_index"]), int(r["sequence"])])

    # ---- frozen minutes machinery (frames, causal prior DB) from ablation.py
    frames_by_game, rest_by_game, prior_db, _samples, _sbd = ablation._build_minutes_training_data(
        games, plays_by_id)
    rot_model = minutes.RotationModel.from_dict(comp["minutes"]["rotation_model"])
    projector = minutes.MinutesProjector(rot_model, prior_db)
    cand = {"regime_x": comp["regime_x"], "pace_mod": comp["pace_mod"],
            "game_fx": comp["game_fx"], "rev": float(comp["rev"])}
    if sorted(cand["regime_x"]["tier1"].keys()) != [
            "lead_dur_factor", "lead_to_excess", "trail_dur_factor", "trailing_dist"]:
        print("FAIL: config regime_x.tier1 keys do not match the M4 cand construction", flush=True)
        return 2

    install_seed_patch()

    # ---- per-game generation (serial, resume-safe)
    t_start = time.time()
    done_games = 0
    total_games = 0
    determinism_check: dict[str, Any] = {}
    for g in games:
        gid = g["game_id"]
        if only is not None and gid not in only:
            continue
        total_games += 1
        game_csv = work_dir / f"{gid}.csv"
        rows = sorted(prob_by_game[gid], key=lambda r: int(r["event_index"]))
        if game_csv.exists():
            existing = [l for l in game_csv.read_text().strip().splitlines() if l]
            if len(existing) == EVENTS_PER_GAME + 1 and existing[0] == "game_id,sequence,p_full":
                done_games += 1
                continue
        base_pr = priors.compute_team_priors_for_game(g, obs_list, cfg["league_params"])
        st_list = states_by_id[gid]
        idx_by_seq = {s["sequence"]: i for i, s in enumerate(st_list)}
        frames = frames_by_game[gid]
        if len(frames) != len(st_list):
            print(f"FAIL: game {gid}: {len(frames)} frames vs {len(st_list)} states", flush=True)
            return 2
        game_ctx = {"game_id": gid, "date": g["date"], "home_team_id": g["home_team_id"],
                    "away_team_id": g["away_team_id"], "rest_by_team": rest_by_game[gid]}
        out_lines = ["game_id,sequence,p_full"]
        for r in rows:
            state = r["state"]
            seq = int(state["sequence"])
            frame = frames[idx_by_seq[seq]]
            priors_snap = {aid: prior_db.prior_for(aid, game_ctx) for aid in frame["players"]}
            projection = projector.project(frame, game_ctx, priors_snap)
            state_att = integrated.attach_lineups(state, frame, projection)
            players_blk = {"active": True, "neutral": False,
                           "home": integrated.build_player_block(projection, "HOME"),
                           "away": integrated.build_player_block(projection, "AWAY")}
            m1_pr = integrated.minutes_weighted_priors(base_pr, projection)
            m1_pr["players"] = players_blk
            _SeedHolder.value = prescribed_seed(gid, seq)
            res = engine5.simulate5(state_att, m1_pr, (gid, seq), N_PATHS, cand=cand)
            p_full = float(res["p_home_win"])
            if not (0.0 <= p_full <= 1.0) or p_full != p_full:
                print(f"FAIL: invalid p_full {p_full} for {gid} seq {seq}", flush=True)
                return 2
            if not determinism_check:
                res2 = engine5.simulate5(state_att, m1_pr, (gid, seq), N_PATHS, cand=cand)
                determinism_check = {
                    "game_id": gid, "sequence": seq,
                    "p_first": p_full, "p_repeat": float(res2["p_home_win"]),
                    "identical": bool(float(res2["p_home_win"]) == p_full),
                }
                if not determinism_check["identical"]:
                    print("FAIL: prescribed-seed repeat did not reproduce p_full", flush=True)
                    return 2
            out_lines.append(f"{gid},{seq},{fmt_p(p_full)}")
        tmp = game_csv.with_suffix(".csv.tmp")
        tmp.write_text("\n".join(out_lines) + "\n")
        tmp.replace(game_csv)
        done_games += 1
        print(f"game {gid} done ({done_games}/{total_games}) "
              f"elapsed {time.time() - t_start:.0f}s", flush=True)

    if only is not None:
        print(f"PARTIAL RUN (--only-games): {done_games} games written to {work_dir}", flush=True)
        return 0

    # ---- combine into the canonical output
    all_rows: list[tuple[str, int, str]] = []
    for g in games:
        gid = g["game_id"]
        lines = (work_dir / f"{gid}.csv").read_text().strip().splitlines()
        if lines[0] != "game_id,sequence,p_full" or len(lines) != EVENTS_PER_GAME + 1:
            print(f"FAIL: per-game file for {gid} incomplete at combine time", flush=True)
            return 2
        for line in lines[1:]:
            gg, ss, pp = line.split(",")
            if gg != gid:
                print(f"FAIL: game_id mismatch in per-game file {gid}", flush=True)
                return 2
            all_rows.append((gg, int(ss), pp))
    manifest_key_set = {(r["game_id"], int(r["sequence"])) for r in probability}
    if {(a, b) for a, b, _ in all_rows} != manifest_key_set or len(all_rows) != EXPECTED_EVENTS:
        print("FAIL: combined keys do not match the probability manifest exactly", flush=True)
        return 2
    all_rows.sort(key=lambda t: (t[0].encode("utf-8"), t[1]))
    buf = io.StringIO()
    buf.write("game_id,sequence,p_full\n")
    for gg, ss, pp in all_rows:
        buf.write(f"{gg},{ss},{pp}\n")
    tmp_out = args.output.with_suffix(".csv.tmp")
    tmp_out.write_text(buf.getvalue())
    tmp_out.replace(args.output)

    engine_hashes = {}
    for mod_name in ("engine", "engine2", "engine3", "engine4", "engine5",
                     "integrated", "minutes", "ingame", "ingame2", "ablation"):
        mod = sys.modules.get(mod_name)
        if mod is not None and getattr(mod, "__file__", None):
            engine_hashes[f"{mod_name}.py"] = sha256_file(Path(mod.__file__))
    run_record = {
        "generator": "live-nba-model/generate_full_manifest.py",
        "generator_sha256": sha256_file(Path(__file__)),
        "config_sha256": hashes["config"],
        "input_hashes": {k: hashes[k] for k in ("games.jsonl", "plays.jsonl")},
        "code_hashes": {**{k: hashes[k] for k in ("fit_dev.py", "pbp.py", "priors.py")},
                        **engine_hashes},
        "numpy_version": np.__version__,
        "python_version": sys.version.split()[0],
        "n_paths_per_state": N_PATHS,
        "seed_contract": 'seed = int.from_bytes(sha256(ascii json ["MOD58-REPLACEMENT-CRN-v1", '
                         'game_id, sequence])[:8], "big", unsigned); engine native stream '
                         'np.random.default_rng(SeedSequence(seed)) initialized afresh per state',
        "games": EXPECTED_GAMES, "events": EXPECTED_EVENTS,
        "determinism_check": determinism_check,
        "output_sha256": sha256_file(args.output),
        "manifest_keys_sha256": sha256_file(keys_path),
        "wall_time_s": time.time() - t_start,
    }
    (args.output.parent / "generate_full_manifest.run.json").write_text(
        json.dumps(run_record, indent=2))
    print(f"DONE games={EXPECTED_GAMES} events={EXPECTED_EVENTS} "
          f"output_sha256={run_record['output_sha256']} wall={run_record['wall_time_s']:.0f}s",
          flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
