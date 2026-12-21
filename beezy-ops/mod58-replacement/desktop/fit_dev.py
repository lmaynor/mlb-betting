#!/usr/bin/env python3
"""MOD-58 replacement dev fit — desktop job script (Astra Ultra ruling, 2026-12-20).

Usage:
  python fit_dev.py DATA_DIR CODE_DIR OUT_DIR [--max-games N] [--full-preds FILE]
  python fit_dev.py --smoke OUT_DIR [CODE_DIR]

Canonical model code is the branch's model/ package, copied flat into
CODE_DIR: features.py, gam.py, calibration.py (the locked candidate
implementation), plus the EXISTING pbp.py / priors.py copied unchanged from
~/workspace/beezy/live-nba-model/. The nested chronological fit is
gam.fit_gam_chronological itself (expanding outer folds; penalty from the
locked grid {1e-4,1e-3,1e-2,1e-1} chosen by inner chronological validation;
sigmoid calibration fitted on inner-OOF predictions within each outer
training period only).

DATA_DIR holds games.jsonl / plays.jsonl; the dev split (date <= 20261129)
is enforced here regardless of file contents. The frozen MOD-58 evaluation
games are never read: every game after 20261129 is excluded before any
reconstruction.

Writes OUT_DIR/results.json and OUT_DIR/manifest.json.

Baseline comparator (packet sec. 1.4): possession-blind logistic on
(total_sec_rem/2880, margin_diff, pretip_engine_prob), coefficients
[0.22704678256055788, 0.23889531049361362, 4.058312284694355], intercept
-2.3076984254880406. pretip_engine_prob is NOT available in this frame (no
engine probabilities are computed by this package), so the causal pre-tip
GAM prediction (the fold model + its calibrator, on the same game's
pre-tip state) is used instead. This substitution is recorded in
results.json and manifest.json.

Precision planning (preregistration section 4): if --full-preds supplies a
JSONL of frozen-FULL predictions on the identical probability-manifest rows
({game_id, event_index, p_full}), results.json also carries s_D, the SD of
paired per-game LL differences (candidate calibrated minus FULL), and the
implied game count N. Without that file, s_D is reported as not computed;
no substitute comparator is silently used for the count.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np

BASELINE_COEF = np.array([0.22704678256055788, 0.23889531049361362, 4.058312284694355])
BASELINE_INTERCEPT = -2.3076984254880406
PRETIP_NOTE = ("pretip_engine_prob unavailable in this frame; causal pre-tip GAM "
               "prediction (fold model + calibrator) used as the baseline's third feature")
DEV_MAX_DATE = "20261129"
HASH_PREFIX = "mod58-replacement-v1"


# ---------------------------------------------------------------- manifests
def is_decision_eligible(state: dict) -> bool:
    """Causally eligible in-play event state: exclude pre-tip and banned clocks
    (Q4 <= 1:00 remaining, and all overtime) and review-active states."""
    if state.get("play_type") == "PreTip" or int(state.get("sequence") or 0) == 0:
        return False
    if state.get("review_active"):
        return False
    period = int(state["period"])
    if period > 4:
        return False  # OT banned for the decision population
    if period == 4 and float(state["clock_seconds_remaining"]) <= 60.0:
        return False  # Q4 <= 1:00 banned
    return True


def build_manifests(per_game_states: dict[str, list[dict]]) -> tuple[list[dict], list[dict]]:
    """Return (decision_manifest, probability_manifest). Event index = position in
    the game's chronological eligible-state sequence. Probability manifest: at
    most 24 fixed-hash-sampled events per game, sha256('mod58-replacement-v1|game_id|event_index'),
    smallest hashes win; restored to chronological order."""
    decision, probability = [], []
    for gid in sorted(per_game_states):
        eligible = [s for s in per_game_states[gid] if is_decision_eligible(s)]
        rows = []
        for idx, s in enumerate(eligible):
            row = {"game_id": gid, "date": s["date"], "event_index": idx,
                   "sequence": s.get("sequence"), "play_id": s.get("play_id"),
                   "period": int(s["period"]),
                   "clock_seconds_remaining": float(s["clock_seconds_remaining"]),
                   "state": s}
            rows.append(row)
            decision.append(row)
        if len(rows) > 24:
            keyed = sorted(rows, key=lambda r: hashlib.sha256(
                f"{HASH_PREFIX}|{gid}|{r['event_index']}".encode()).hexdigest())
            keep = sorted(keyed[:24], key=lambda r: r["event_index"])
        else:
            keep = rows
        probability.extend(keep)
    return decision, probability


# ---------------------------------------------------------------- metrics
def log_loss(y, p) -> float:
    p = np.clip(np.asarray(p, float), 1e-8, 1 - 1e-8)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log1p(-p)))


def brier(y, p) -> float:
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def per_game_ll(y, p, game_id):
    """Mean per-state LL within each game -> {game_id: ll}."""
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), 1e-8, 1 - 1e-8)
    ll = -(y * np.log(p) + (1 - y) * np.log1p(-p))
    out: dict[str, list] = {}
    for g, v in zip(game_id, ll):
        out.setdefault(str(g), []).append(float(v))
    return {g: float(np.mean(v)) for g, v in out.items()}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_outputs(out_dir: Path, results: dict, manifest: dict) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "results.json").write_text(json.dumps(results, indent=2))
    manifest["files"] = {"results.json": sha256_file(out_dir / "results.json")}
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2))


# ---------------------------------------------------------------- evaluation
def evaluate_fit(fit, row_meta, pretip_X_by_game, full_preds=None):
    """row_meta: per-OOF-row dicts aligned with fit['oof'] order:
    {game_id, date, event_index, sec_rem, margin}. Returns (oof_rows, summary)."""
    from scipy.special import expit
    import calibration as calib_mod

    fold_of_game = {}
    for fold in fit["folds"]:
        for g in fold["test_game_ids"]:
            fold_of_game[str(g)] = fold
    oof_rows = []
    for part, meta in zip(fit["oof"], row_meta):
        fold = fold_of_game[str(meta["game_id"])]
        pretip_p = float(calib_mod.apply_calibration(
            fold["model"].predict_proba(pretip_X_by_game[str(meta["game_id"])].reshape(1, -1)),
            fold["calibration_ab"])[0])
        base_X = np.array([meta["sec_rem"] / 2880.0, meta["margin"], pretip_p])
        p_base = float(expit(base_X @ BASELINE_COEF + BASELINE_INTERCEPT))
        row = {"game_id": str(meta["game_id"]), "date": meta["date"],
               "event_index": meta["event_index"], "y": float(part["y"][0]) if np.ndim(part["y"]) else float(part["y"]),
               "p_gam_raw": float(np.ravel(part["p_raw"])[0]),
               "p_gam_cal": float(np.ravel(part["p_calibrated"])[0]),
               "p_baseline": p_base}
        if full_preds is not None:
            key = (row["game_id"], row["event_index"])
            if key in full_preds:
                row["p_full"] = full_preds[key]
        oof_rows.append(row)
    y = np.array([r["y"] for r in oof_rows])
    summary = {
        "n": int(len(oof_rows)),
        "ll_gam_cal": log_loss(y, [r["p_gam_cal"] for r in oof_rows]),
        "ll_gam_raw": log_loss(y, [r["p_gam_raw"] for r in oof_rows]),
        "ll_baseline": log_loss(y, [r["p_baseline"] for r in oof_rows]),
        "brier_gam_cal": brier(y, [r["p_gam_cal"] for r in oof_rows]),
        "brier_baseline": brier(y, [r["p_baseline"] for r in oof_rows]),
    }
    pg_gam = per_game_ll(y, [r["p_gam_cal"] for r in oof_rows], [r["game_id"] for r in oof_rows])
    pg_base = per_game_ll(y, [r["p_baseline"] for r in oof_rows], [r["game_id"] for r in oof_rows])
    d = np.array([pg_gam[g] - pg_base[g] for g in sorted(pg_gam)])
    summary["paired_per_game_dLL_vs_baseline"] = {
        "mean": float(d.mean()), "sd": float(d.std(ddof=1)) if len(d) > 1 else None,
        "n_games": int(len(d))}
    if full_preds is not None:
        rows_f = [r for r in oof_rows if "p_full" in r]
        if rows_f:
            yf = np.array([r["y"] for r in rows_f])
            pg_full = per_game_ll(yf, [r["p_full"] for r in rows_f], [r["game_id"] for r in rows_f])
            pg_cand = per_game_ll(yf, [r["p_gam_cal"] for r in rows_f], [r["game_id"] for r in rows_f])
            df_ = np.array([pg_cand[g] - pg_full[g] for g in sorted(pg_full)])
            s_d = float(df_.std(ddof=1)) if len(df_) > 1 else None
            n_games = None
            if s_d:
                n_games = int(np.ceil(((1.96 + 0.8416) * s_d / 0.0005) ** 2))
            summary["precision_vs_full"] = {
                "s_D": s_d, "mean_per_game_dLL": float(df_.mean()),
                "n_games_paired": int(len(df_)),
                "implied_N_games": n_games,
                "implied_N_games_bounded": (min(max(n_games, 100), 4000) if n_games else None)}
        else:
            summary["precision_vs_full"] = {"s_D": None, "note": "no overlapping full preds"}
    else:
        summary["precision_vs_full"] = {"s_D": None,
                                        "note": "frozen-FULL predictions on this manifest not supplied"}
    return oof_rows, summary


def order_oof_meta(fit, row_meta):
    """Order per-row metadata to match fit_gam_chronological's OOF order:
    folds in order, test games in chunk (chronological) order."""
    by_game = {}
    for m in row_meta:
        by_game.setdefault(str(m["game_id"]), []).append(m)
    out = []
    for fold in fit["folds"]:
        for g in fold["test_game_ids"]:
            out.extend(by_game[str(g)])
    return out


def expand_oof(fit, row_meta):
    """fit_gam_chronological returns one oof part per test GAME (arrays);
    expand to per-row parts aligned with row_meta (chronological per game)."""
    parts = []
    for part in fit["oof"]:
        ys = np.ravel(part["y"])
        for i in range(len(ys)):
            parts.append({"y": float(ys[i]), "p_raw": float(np.ravel(part["p_raw"])[i]),
                          "p_calibrated": float(np.ravel(part["p_calibrated"])[i])})
    assert len(parts) == len(row_meta), (len(parts), len(row_meta))
    return parts


def latency_benchmark(model, cal_ab, feature_states, n_min=1000):
    """Per-call latency: feature construction + predict + calibration."""
    import calibration as calib_mod
    import features as feat_mod
    times = []
    reps = feature_states * (n_min // max(1, len(feature_states)) + 1)
    for rs, priors_row in reps[:max(n_min, len(feature_states))]:
        t0 = time.perf_counter()
        x = feat_mod.features_for_state(rs, priors_row)
        p = model.predict_proba(x.reshape(1, -1))
        calib_mod.apply_calibration(p, cal_ab)
        times.append((time.perf_counter() - t0) * 1000.0)
    times = np.array(times)
    return {"n_calls": int(len(times)), "p50_ms": float(np.percentile(times, 50)),
            "p99_ms": float(np.percentile(times, 99)), "mean_ms": float(times.mean())}


def fold_summaries(fit):
    out = []
    for fold in fit["folds"]:
        out.append({
            "fold": fold["fold"],
            "train_games": len(fold["train_game_ids"]),
            "test_games": len(fold["test_game_ids"]),
            "train_max_date": str(fold["train_max_date"]),
            "test_min_date": str(fold["test_min_date"]),
            "chosen_penalty": fold["chosen_penalty"],
            "inner_scores": {str(k): v for k, v in fold["inner_scores"].items()},
            "calibration_ab": [float(fold["calibration_ab"][0]), float(fold["calibration_ab"][1])],
            "coefficients_standardized": [float(c) for c in fold["coefficients"]],
            "coefficients_original_scale": [float(c) for c in fold["coefficients_original_scale"]],
            "intercept_original_scale": float(fold["intercept_original_scale"]),
        })
    return out


# ---------------------------------------------------------------- real mode
def run_real(data_dir: Path, code_dir: Path, out_dir: Path, max_games=None, full_preds_path=None) -> int:
    t0 = time.time()
    sys.path.insert(0, str(code_dir))
    import pbp, priors, features, gam  # noqa: E402

    games_raw = [json.loads(l) for l in open(data_dir / "games.jsonl") if l.strip()]
    games = sorted([g for g in games_raw if str(g["date"]) <= DEV_MAX_DATE],
                   key=lambda g: (g["date"], g["game_id"]))
    if max_games:
        games = games[:max_games]
    gids = {g["game_id"] for g in games}
    plays_by_id: dict[str, list] = {g: [] for g in gids}
    for line in open(data_dir / "plays.jsonl"):
        if not line.strip():
            continue
        p = json.loads(line)
        if p["game_id"] in gids and str(p["date"]) <= DEV_MAX_DATE:
            plays_by_id[p["game_id"]].append(p)

    states_by_id, obs_list = {}, []
    for g in games:
        st, _ = pbp.reconstruct_game_states(g, plays_by_id[g["game_id"]])
        states_by_id[g["game_id"]] = st
        obs_list.append(priors.extract_game_observations(g, st))
    decision, probability = build_manifests(states_by_id)
    prob_by_game: dict[str, list] = {}
    for r in probability:
        prob_by_game.setdefault(r["game_id"], []).append(r)

    games_frame, row_meta, pretip_X_by_game, latency_states = [], [], {}, []
    for g in games:
        gid = g["game_id"]
        bundle = priors.compute_team_priors_for_game(g, obs_list)
        y = 1.0 if int(g["home_score"]) > int(g["away_score"]) else 0.0
        pretip_X_by_game[gid] = features.features_for_state(pbp.pre_tip_state(g), bundle)
        rows = sorted(prob_by_game.get(gid, []), key=lambda r: r["event_index"])
        if not rows:
            continue
        X = np.array([features.features_for_state(r["state"], bundle) for r in rows])
        games_frame.append({"game_id": gid, "date": g["date"], "X": X,
                            "y": np.full(len(rows), y)})
        for r in rows:
            fs, _ = features.adapt_state(r["state"], bundle)
            row_meta.append({"game_id": gid, "date": g["date"], "event_index": r["event_index"],
                             "sec_rem": fs["forecast_seconds"], "margin": fs["home_margin"]})
        if len(latency_states) < 1200:
            latency_states.extend((r["state"], bundle) for r in rows[:8])

    fit = gam.fit_gam_chronological(games_frame, n_outer_folds=3, inner_folds=2)
    row_meta = order_oof_meta(fit, row_meta)
    fit["oof"] = expand_oof(fit, row_meta)
    full_preds = None
    if full_preds_path:
        full_preds = {}
        for line in open(full_preds_path):
            if line.strip():
                r = json.loads(line)
                full_preds[(str(r["game_id"]), int(r["event_index"]))] = float(r["p_full"])
    oof_rows, summary = evaluate_fit(fit, row_meta, pretip_X_by_game, full_preds)

    # Latency: one GAM at the modal chosen penalty, fit on all dev rows.
    from collections import Counter
    modal_pen = Counter(f["chosen_penalty"] for f in fit["folds"]).most_common(1)[0][0]
    Xall = np.vstack([gf["X"] for gf in games_frame])
    yall = np.concatenate([gf["y"] for gf in games_frame])
    gall = np.concatenate([np.full(len(gf["y"]), str(gf["game_id"])) for gf in games_frame])
    lat_model = gam.PenalizedLogisticGAM(modal_pen).fit(Xall, yall, gall)
    lat = latency_benchmark(lat_model, fit["folds"][-1]["calibration_ab"], latency_states)

    results = {"mode": "real", "dev_max_date": DEV_MAX_DATE,
               "n_games": len(games_frame), "n_decision_events": len(decision),
               "n_probability_events": len(probability),
               "folds": fold_summaries(fit), "oof_summary": summary,
               "oof": oof_rows, "latency": lat,
               "baseline_pretip_prob_source": PRETIP_NOTE,
               "baseline_coef": BASELINE_COEF.tolist(), "baseline_intercept": BASELINE_INTERCEPT}
    manifest = {"mode": "real", "exit_status": 0, "wall_time_s": time.time() - t0,
                "row_counts": {"games": len(games_frame),
                               "plays": sum(len(v) for v in plays_by_id.values()),
                               "decision_events": len(decision),
                               "probability_events": len(probability),
                               "oof_rows": len(oof_rows)},
                "input_hashes": {n: sha256_file(data_dir / n) for n in ("games.jsonl", "plays.jsonl")},
                "code_hashes": {p.name: sha256_file(p) for p in sorted(code_dir.glob("*.py"))},
                "pretip_note": PRETIP_NOTE,
                "versions": {"numpy": np.__version__}}
    import scipy
    manifest["versions"]["scipy"] = scipy.__version__
    write_outputs(out_dir, results, manifest)
    print(f"DONE games={len(games_frame)} prob_events={len(probability)} "
          f"oof_ll_gam={summary['ll_gam_cal']:.4f} oof_ll_base={summary['ll_baseline']:.4f} "
          f"p99ms={lat['p99_ms']:.2f}", flush=True)
    return 0


# ---------------------------------------------------------------- smoke mode
def run_smoke(out_dir: Path, code_dir: Path) -> int:
    t0 = time.time()
    sys.path.insert(0, str(code_dir))
    import features, gam  # noqa: E402
    rng = np.random.default_rng(58)
    base_priors = {"home": {"off_ppp": 1.14, "def_ppp": 1.10, "pace": 200.0, "ft_pct": 0.78,
                            "poss_played": 2000.0, "b2b": False},
                   "away": {"off_ppp": 1.10, "def_ppp": 1.12, "pace": 198.0, "ft_pct": 0.77,
                            "poss_played": 2000.0, "b2b": False},
                   "league": {"league_ppp": 1.134, "hca_ppp": 0.0166, "b2b_ppp": -0.019,
                              "league_ft_pct": 0.778}}
    games_frame, row_meta, pretip_X_by_game, latency_states = [], [], {}, []
    for gi in range(16):
        gid = f"smoke{gi:03d}"
        margin = 0.0
        states = []
        for ei in range(60):
            margin += rng.normal(0, 2.0)
            period = 1 + ei // 15
            clock = max(30.0, 720.0 - (ei % 15) * 48.0)
            states.append({
                "period": period, "clock_seconds_remaining": clock,
                "home_score": 50 + int(max(0, margin)), "away_score": 50 + int(max(0, -margin)),
                "poss_team": "HOME" if ei % 2 == 0 else "AWAY", "shot_clock": 14.0,
                "ft_pending": None, "team_fouls_home": 3, "team_fouls_away": 4,
                "timeouts_home": 7, "timeouts_away": 7, "review_active": False})
        y = 1.0 if margin + rng.normal(0, 3.0) > 0 else 0.0
        X = np.array([features.features_for_state(s, base_priors) for s in states])
        games_frame.append({"game_id": gid, "date": f"202611{1 + gi:02d}", "X": X,
                            "y": np.full(len(states), y)})
        pretip_state = dict(states[0], period=1, clock_seconds_remaining=720.0,
                            home_score=0, away_score=0)
        pretip_X_by_game[gid] = features.features_for_state(pretip_state, base_priors)
        for ei, s in enumerate(states):
            fs, _ = features.adapt_state(s, base_priors)
            row_meta.append({"game_id": gid, "date": f"202611{1 + gi:02d}", "event_index": ei,
                             "sec_rem": fs["forecast_seconds"], "margin": fs["home_margin"]})
        latency_states.extend((s, base_priors) for s in states[:8])
    fit = gam.fit_gam_chronological(games_frame, n_outer_folds=3, inner_folds=2)
    row_meta = order_oof_meta(fit, row_meta)
    fit["oof"] = expand_oof(fit, row_meta)
    oof_rows, summary = evaluate_fit(fit, row_meta, pretip_X_by_game, None)
    lat_model = fit["folds"][-1]["model"]
    lat = latency_benchmark(lat_model, fit["folds"][-1]["calibration_ab"], latency_states)
    results = {"mode": "smoke", "n_games": 16, "n_probability_events": len(row_meta),
               "folds": fold_summaries(fit), "oof_summary": summary, "latency": lat,
               "baseline_pretip_prob_source": PRETIP_NOTE}
    manifest = {"mode": "smoke", "exit_status": 0, "wall_time_s": time.time() - t0,
                "row_counts": {"probability_events": len(row_meta), "oof_rows": len(oof_rows)},
                "pretip_note": PRETIP_NOTE, "versions": {"numpy": np.__version__}}
    write_outputs(out_dir, results, manifest)
    print(f"SMOKE OK oof_ll_gam={summary['ll_gam_cal']:.4f} "
          f"oof_ll_base={summary['ll_baseline']:.4f} p99ms={lat['p99_ms']:.2f}", flush=True)
    return 0


def main(argv: list[str]) -> int:
    if "--smoke" in argv:
        argv = [a for a in argv if a != "--smoke"]
        out_dir = Path(argv[0])
        code_dir = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve().parent / "code"
        return run_smoke(out_dir, code_dir)
    data_dir, code_dir, out_dir = Path(argv[0]), Path(argv[1]), Path(argv[2])
    max_games = None
    if "--max-games" in argv:
        max_games = int(argv[argv.index("--max-games") + 1])
    full_preds = None
    if "--full-preds" in argv:
        full_preds = Path(argv[argv.index("--full-preds") + 1])
    return run_real(data_dir, code_dir, out_dir, max_games, full_preds)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
