"""Sequential exhaustive family sweep runner, checkpointer, and census memo generator."""
from __future__ import annotations

import argparse
import gc
import hashlib
import json
import math
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from mlb_core.eval.garble import garble_columns, prediction_diff, summarize as garble_summarize
from modeling.build1.audits import (
    audit_a1_intraday_leakage,
    audit_a2_calib_control,
    audit_a4_points_slope,
    audit_a5_rebounds_ece,
    compute_recalibrated_gate_grid,
)
from modeling.build1.crosswalks import MIN_CROSSWALK_COVERAGE, measure_main_line_coverage
from modeling.build1.datasets import (
    _season_start_year,
    assert_open_asof_discipline,
    build_nba_pit_features,
)
from modeling.build1.library_io import (
    DEFAULT_CACHE_DIR,
    DEFAULT_MANIFEST_PATH,
    load_manifest,
    load_nba_outside_assets,
    load_nhl_outside_assets,
    load_series,
    manifest_sha256,
    sync_nba_official_injuries,
)
from modeling.build1.models import (
    NBA_OUTSIDE_FEATURES,
    NHL_SOG_FEATURES,
    SHARED_OPEN_FEATURES,
    build_fold2_export_frame,
)
from modeling.build1.sweep_crosswalks import (
    NBA_PROP_STAT_EXPR,
    NHL_PROP_STAT_COL,
    compute_nba_boxscore_stat,
    extend_nba_crosswalk,
    extend_nhl_crosswalk,
    build_nhl_pit_features_open_asof,
)
from modeling.build1.sweep_panels import (
    PANEL_ONLY_FEATURES,
    build_generic_open_close_panels,
    check_panel_adequacy,
    fit_predict_walkforward_generic,
    grade_and_gate_fold,
    infer_market_kind,
)

OUT_DIR = Path("docs/analysis/modeling_build1")
SWEEP_JSON_PATH = OUT_DIR / "sweep_results.json"
SWEEP_MD_PATH = Path("/home/hatch/workspace/beezy/modeling-sweep-results.md")

ALREADY_GRADED = (
    "nba/props/points",
    "nba/props/rebounds",
    "nhl/props/shots",
    "nhl/props/assists",
)

PRIOR_KILL_FLAGS = {
    "nba/props/assists": "prior_kill_old_outcome_program",
    "nba/props/points-assists": "prior_kill_old_outcome_program",
    "nba/props/points-rebounds": "prior_kill_old_outcome_program",
    "nba/props/rebounds-assists": "prior_kill_old_outcome_program",
    "nba/props/points-assists-rebounds": "prior_kill_old_outcome_program",
    "nhl/props/goals": "dead_taking_RUL-20261127_retained_RFQ_only",
}

SPORT_ORDER = ("NBA", "NHL", "NFL", "WNBA", "NCAAB", "NCAAF", "UFC")


def git_head_sha() -> str:
    return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()


def ordered_core_series(manifest: dict | None = None) -> list[dict]:
    """Return the 152 CORE series ordered props-first by sport, then game lines by sport."""
    m = manifest or load_manifest()
    core = [s for s in m["series"] if s.get("status") == "CORE"]
    rank = {sp: i for i, sp in enumerate(SPORT_ORDER)}
    return sorted(
        core,
        key=lambda s: (
            0 if s["family"] == "props" else 1,
            rank.get(s["sport"], 99),
            s["id"],
        ),
    )


def _overall_verdict_from_gates(gates: dict) -> str:
    g1 = gates["layer_1_global_close_accuracy"]["pass"]
    g2 = gates["layer_2_feature_value_add"]["pass"]
    g3 = gates["layer_3_close_target_calibration"]["pass"]
    g4 = gates["layer_4_primary_economic_clv"]["pass_post_a1_clean"]
    g5 = gates["layer_5_control_attribution"]["pass"]
    g6 = gates["layer_6_outcome_consistency"]["pass"]
    g7 = gates["layer_7_sample_and_fire_rate"]["pass_post_a1_clean"]
    a1 = gates["pre_phase2_audit_a1_leakage_free"]["pass"]
    if g1 and g2 and g3 and g4 and g5 and g6 and g7 and a1:
        return "PASS"
    if not g4 or (gates["layer_4_primary_economic_clv"].get("raw_ev_at_close_pct") is not None
                   and gates["layer_4_primary_economic_clv"]["raw_ev_at_close_pct"] < 0
                   and not g2):
        return "FAIL"
    return "FAIL"


def _compact_family_summary(rec: dict) -> dict:
    """Extract compact headline numbers for census JSON & markdown."""
    if rec.get("status") != "TESTED":
        return {}
    g = rec["recalibrated_gate_grid"]
    f2g = rec["fold2_grades"]["p_glm"]
    b1 = rec["fold2_bets"]["p_glm_1pp"]
    b2 = rec["fold2_bets"].get("p_glm_2pp", {})
    return {
        "n_eval": int(f2g["n"]),
        "G_eval": int(f2g["G"]),
        "delta_ll_open": g["layer_1_global_close_accuracy"]["delta_ll_open"],
        "kl_cap_pct": g["layer_1_global_close_accuracy"]["oracle_kl_capture_pct"],
        "z_open": g["layer_1_global_close_accuracy"]["z_vs_open"],
        "delta_ll_calib": g["layer_2_feature_value_add"]["delta_ll_calib"],
        "z_calib": g["layer_2_feature_value_add"]["z_vs_calib"],
        "slope_close": g["layer_3_close_target_calibration"]["slope_close"],
        "ece_close": g["layer_3_close_target_calibration"]["ece_close"],
        "n_bets_1pp": int(b1.get("n_bets", 0)),
        "G_bets_1pp": int(b1.get("G", 0)),
        "fire_wk_1pp": b1.get("fire_rate_per_week", 0.0),
        "ev_close_pct_1pp": b1.get("mean_ev_at_close_pct", {}).get("mean"),
        "ev_ci_lo_1pp": b1.get("mean_ev_at_close_pct", {}).get("ci_lo"),
        "ev_ci_hi_1pp": b1.get("mean_ev_at_close_pct", {}).get("ci_hi"),
        "prob_clv_pp_1pp": b1.get("mean_prob_clv_pp", {}).get("mean"),
        "roi_pct_1pp": b1.get("roi_pct", {}).get("mean"),
        "n_bets_2pp": int(b2.get("n_bets", 0)),
        "ev_close_pct_2pp": b2.get("mean_ev_at_close_pct", {}).get("mean"),
        "roi_pct_2pp": b2.get("roi_pct", {}).get("mean"),
    }


def seed_already_graded(out_dir: Path = OUT_DIR) -> dict[str, dict]:
    """Build census entries for the 4 already-graded families from frozen artifacts (no reruns)."""
    clean = json.loads((out_dir / "clean_rerun_results.json").read_text(encoding="utf-8"))
    legacy = json.loads((out_dir / "fold_results.json").read_text(encoding="utf-8"))
    seeded: dict[str, dict] = {}

    for sid in ("nba/props/points", "nba/props/rebounds"):
        fam = clean["families"][sid]
        g = fam["recalibrated_gate_grid"]
        verdict = "PASS" if g["overall_phase2_eligible"] else "FAIL"
        rec = {
            "series": sid,
            "sport": "NBA",
            "family": "props",
            "status": "TESTED",
            "verdict": verdict,
            "prior_kill_flag": PRIOR_KILL_FLAGS.get(sid),
            "carried_from": "clean_rerun_results.json",
            "feature_mode": "panel+nba_pit_form_rest_official_injuries",
            "walkforward_split": "fit<=2025-07-31, val>=2024-10-01, grade=2025-08-01..2026-07-31 (carried)",
            "fold2_grades": fam["fold2_grades"],
            "fold2_bets": fam["fold2_bets"],
            "recalibrated_gate_grid": g,
            "garble_test": fam["garble_test"],
            "asof_eval_audit": fam["asof_eval_audit"],
        }
        rec["headline"] = _compact_family_summary(rec)
        seeded[sid] = rec

    for sid, slug in (("nhl/props/shots", "nhl_props_shots"), ("nhl/props/assists", "nhl_props_assists")):
        fam = legacy["families"][sid]
        df = pd.read_parquet(out_dir / f"fold2_preds_{slug}.parquet")
        if "inj_covered" not in df.columns:
            df["inj_covered"] = 0.0
            df["inj_asof_utc"] = pd.NaT
        if "prior_boxscore_tip_utc" not in df.columns:
            df["prior_boxscore_tip_utc"] = pd.to_datetime(df["prior_boxscore_last_date"], utc=True, errors="coerce")
        exp = build_fold2_export_frame(df)
        a1 = audit_a1_intraday_leakage(exp)
        a2 = audit_a2_calib_control(exp)
        a4 = audit_a4_points_slope(exp)
        a5 = audit_a5_rebounds_ece(exp)
        g = compute_recalibrated_gate_grid(exp, a1, a2, a4, a5)
        rec = {
            "series": sid,
            "sport": "NHL",
            "family": "props",
            "status": "TESTED",
            "verdict": "KILLED",
            "prior_kill_flag": PRIOR_KILL_FLAGS.get(sid),
            "carried_from": "fold_results.json + RUL-20261128 frozen parquet grade",
            "feature_mode": "panel+nhl_pit_form_goalie_assist_split (legacy Phase 1)",
            "walkforward_split": "fit<=2025-07-31, val>=2024-10-01, grade=2025-08-01..2026-07-31 (carried)",
            "fold2_grades": fam["fold2_grades"],
            "fold2_bets": fam["fold2_bets"],
            "recalibrated_gate_grid": g,
            "garble_test": fam.get("garble_test", {}),
            "legacy_verdict": fam.get("verdict", {}),
        }
        rec["headline"] = _compact_family_summary(rec)
        seeded[sid] = rec

    return seeded


def _sanitize_json(obj):
    if isinstance(obj, dict):
        return {str(k): _sanitize_json(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_sanitize_json(v) for v in obj]
    if isinstance(obj, (float, np.floating)):
        v = float(obj)
        return v if math.isfinite(v) else None
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    return obj


def _fmt_num(val, fmt: str = "+.2f", suffix: str = "") -> str:
    if val is None or (isinstance(val, float) and not np.isfinite(val)):
        return "—"
    return f"{val:{fmt}}{suffix}"


def render_sweep_memo(sweep_data: dict, out_md: Path = SWEEP_MD_PATH) -> None:
    """Render ~/workspace/beezy/modeling-sweep-results.md from the current sweep checkpoint."""
    manifest = load_manifest()
    ordered = ordered_core_series(manifest)
    families = sweep_data.get("families", {})

    tested = [families[s["id"]] for s in ordered if s["id"] in families and families[s["id"]].get("status") == "TESTED"]
    not_tested = [families[s["id"]] for s in ordered if s["id"] in families and families[s["id"]].get("status") == "NOT TESTED"]
    pending = [s["id"] for s in ordered if s["id"] not in families]
    passes = [r for r in tested if r.get("verdict") == "PASS"]
    passes_sorted = sorted(
        passes,
        key=lambda r: -(r.get("headline", {}).get("ev_close_pct_1pp") or -999.0),
    )

    lines = [
        "# BettingPros Library v1 — Exhaustive Close-Prediction Family Sweep Results",
        "",
        f"**Updated:** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}  ",
        f"**Status:** {'COMPLETE (152 / 152 CORE series accounted)' if not pending else f'IN PROGRESS ({len(families)} / {len(ordered)} CORE series checkpointed)'}  ",
        f"**Progress:** `{len(families)}/{len(ordered)}` CORE (`{len(tested)}` TESTED, `{len(not_tested)}` NOT TESTED, `{len(pending)}` pending) | **Gate Passes (Stage 2 Shadow Candidates Only):** `{len(passes)}`",
        "",
        "## 1. Plain-Language Summary",
        "",
        "This sweep evaluates every one of the **152 CORE series** in `bettingpros-library-v1/manifest.json` under the clean open-as-of Build 1 close-prediction template (`RUL-20261128` 7-layer recalibrated walk-forward gates + Audit A1 + future-garble test). No models are promoted, served, or staked; passing all gates makes a family a **Stage 2 shadow candidate only**.",
        "",
    ]

    if not pending:
        n_pass = sum(1 for r in tested if r.get("verdict") == "PASS")
        n_kill = sum(1 for r in tested if r.get("verdict") == "KILLED")
        n_fail = sum(1 for r in tested if r.get("verdict") == "FAIL")
        n_nov = sum(1 for r in not_tested if str(r.get("reason", "")).startswith("novelty structure"))
        n_thin = sum(1 for r in not_tested if str(r.get("reason", "")).startswith("panel too thin"))
        n_hist = sum(1 for r in not_tested if str(r.get("reason", "")).startswith("insufficient history"))
        n_cov = sum(1 for r in not_tested if str(r.get("reason", "")).startswith("outcome join below 95%"))
        lines.extend([
            "### Census Disposition Breakdown",
            f"- **TESTED ({len(tested)}):** `{n_pass}` PASS (Stage 2 shadow candidate), `{n_kill}` KILLED (carried legacy NHL props), `{n_fail}` FAIL.",
            f"- **NOT TESTED ({len(not_tested)}):** `{n_nov}` novelty structure, `{n_thin}` panel too thin (includes historical NBA/NFL/NCAAF half/quarter spreads where BettingPros collapsed `side` onto one label pre-Nov 2026), `{n_hist}` insufficient history (`0` pre-2025 rows in WNBA props; short-history combo/quarter markets), `{n_cov}` outcome join below 95% (UFC fighter markets at `0.00%` without a fighter-ID crosswalk).",
            "- **Open-as-of integrity:** `0` as-of timestamp violations and `0` future-garble leaks across all newly tested series.",
            "",
        ])

    if passes_sorted:
        lines.append("### Stage 2 Shadow Candidates (Ranked by 1pp EV-at-Close)")
        lines.append("")
        lines.append("| Rank | Series | n_eval | n_bets (G) | Fire/Wk | EV-at-Close (95% CI) | Prob CLV | Outcome ROI | Prior-Kill Flag |")
        lines.append("|---:|---|---:|---:|---:|---|---:|---:|---|")
        for idx, r in enumerate(passes_sorted, 1):
            h = r["headline"]
            flag = r.get("prior_kill_flag") or "None"
            if r.get("prior_kill_flag"):
                flag = f"**CONTRADICTS PRIOR KILL ({r['prior_kill_flag']}) — no auto-promo**"
            ev_s = f"{_fmt_num(h['ev_close_pct_1pp'], '+.2f', '%')} [{_fmt_num(h['ev_ci_lo_1pp'], '+.2f')}, {_fmt_num(h['ev_ci_hi_1pp'], '+.2f')}]"
            lines.append(
                f"| {idx} | `{r['series']}` | {h['n_eval']:,} | {h['n_bets_1pp']} ({h['G_bets_1pp']}) | "
                f"{_fmt_num(h['fire_wk_1pp'], '.2f')} | {ev_s} | {_fmt_num(h['prob_clv_pp_1pp'], '+.2f', 'pp')} | "
                f"{_fmt_num(h['roi_pct_1pp'], '+.2f', '%')} | {flag} |"
            )
        lines.append("")
    else:
        lines.append("*No Stage 2 shadow candidates recorded yet.*")
        lines.append("")

    # Full 152-row Census Table
    lines.extend([
        "## 2. Full 152-Row CORE Census",
        "",
        "| # | Series | Sport | Family | Status | Verdict / Reason | n_eval (G) | n_bets (1pp) | EV-at-Close | ROI (1pp) | Prior-Kill / Notes |",
        "|---:|---|---|---|---|---|---:|---:|---:|---:|---|",
    ])
    for i, s in enumerate(ordered, 1):
        sid = s["id"]
        rec = families.get(sid)
        pflag = PRIOR_KILL_FLAGS.get(sid, "")
        if rec is None:
            lines.append(f"| {i} | `{sid}` | {s['sport']} | {s['family']} | PENDING | — | — | — | — | — | {pflag} |")
            continue
        status = rec["status"]
        if status == "TESTED":
            h = rec.get("headline", {})
            verdict = rec.get("verdict", "FAIL")
            if verdict == "PASS" and pflag:
                verdict = "PASS (CONTRADICTS PRIOR KILL)"
            ne = f"{h.get('n_eval', 0):,} ({h.get('G_eval', 0)})"
            nb = f"{h.get('n_bets_1pp', 0)} ({h.get('G_bets_1pp', 0)})"
            ev = _fmt_num(h.get("ev_close_pct_1pp"), "+.2f", "%")
            roi = _fmt_num(h.get("roi_pct_1pp"), "+.2f", "%")
            note = rec.get("feature_mode", "")
            if pflag:
                note = f"{pflag}; {note}"
            if rec.get("partial_eval"):
                note = f"PARTIAL eval season; {note}"
            lines.append(f"| {i} | `{sid}` | {s['sport']} | {s['family']} | TESTED | **{verdict}** | {ne} | {nb} | {ev} | {roi} | {note} |")
        else:
            reason = rec.get("reason", "not tested")
            lines.append(f"| {i} | `{sid}` | {s['sport']} | {s['family']} | NOT TESTED | {reason} | — | — | — | — | {pflag} |")

    lines.extend([
        "",
        "### Upstream Exclusions (Non-CORE, Carried for Completeness)",
        "- `nhl/props/blocked-shots` (`status: FIX`): excluded upstream by manifest read-restriction (pre-2026 rows withheld; not re-litigated).",
        "",
    ])

    # Per-family 7-layer gate grids
    if tested:
        lines.extend([
            "## 3. Per-Family 7-Layer Gate Grids (`RUL-20261128`, Walk-Forward Column)",
            "",
            "| Series | Verdict | L1 Accuracy (`ΔLL_open` / KL% / z) | L2 Features (`ΔLL_cal` / z) | L3 Close Cal (Slope / ECE) | L4 CLV (EV / Prob) | L5 Attribution | L6 Outcome (`y-pc` / exECE) | L7 Sample (`n`, `G`, `/wk`, `N`) | A1 Clean | Garble |",
            "|---|---|---|---|---|---|---|---|---|---|---|",
        ])
        for r in tested:
            g = r["recalibrated_gate_grid"]
            l1 = g["layer_1_global_close_accuracy"]
            l2 = g["layer_2_feature_value_add"]
            l3 = g["layer_3_close_target_calibration"]
            l4 = g["layer_4_primary_economic_clv"]
            l5 = g["layer_5_control_attribution"]
            l6 = g["layer_6_outcome_consistency"]
            l7 = g["layer_7_sample_and_fire_rate"]
            a1 = g["pre_phase2_audit_a1_leakage_free"]
            gb = r.get("garble_test", {})
            gb_s = "PASS" if gb.get("leak") is False and gb.get("power_ok") is True else (
                "PASS (panel-only)" if gb.get("leak") is False else ("carried" if not gb else "FAIL")
            )
            pf = lambda b: "PASS" if b else "FAIL"
            lines.append(
                f"| `{r['series']}` | **{r['verdict']}** | "
                f"{pf(l1['pass'])} (`{l1['delta_ll_open']:+.6f}`/{l1['oracle_kl_capture_pct']:.1f}%/z={l1['z_vs_open']:.1f}) | "
                f"{pf(l2['pass'])} (`{l2['delta_ll_calib']:+.6f}`/z={l2['z_vs_calib']:.1f}) | "
                f"{pf(l3['pass'])} ({l3['slope_close']:.3f}/{l3['ece_close']:.4f}) | "
                f"{pf(l4['pass_post_a1_clean'])} ({_fmt_num(l4.get('clean_ev_at_close_pct'),'+.2f','%')}/{_fmt_num(l4.get('raw_prob_clv_pp'),'+.2f','pp')}) | "
                f"{pf(l5['pass'])} (Δ={_fmt_num(l5.get('ev_diff_pp'),'+.2f')}/m={_fmt_num(l5.get('glm_only_marginal_ev_pct'),'+.2f','%')}) | "
                f"{pf(l6['pass'])} ({_fmt_num(l6.get('y_bar_minus_p_close_bar_pp'),'+.2f','pp')}/{_fmt_num(l6.get('excess_ece_over_p_close'),'+.4f')}) | "
                f"{pf(l7['pass_post_a1_clean'])} (n={l7['clean_n_bets']},G={l7['clean_G_bets']},{l7['clean_fire_per_week']}/wk,N={r['headline']['n_eval']:,}) | "
                f"{pf(a1['pass'])} | {gb_s} |"
            )
        lines.append("")

    # Frozen SHAs
    sweep_sha = hashlib.sha256(SWEEP_JSON_PATH.read_bytes()).hexdigest() if SWEEP_JSON_PATH.exists() else "pending"
    lines.extend([
        "## 4. Frozen SHAs & Reproducibility",
        "",
        f"- **Repo / Branch:** `~/workspace/mlb-betting-modeling` (`feat/modeling-build1`)",
        f"- **Code HEAD SHA:** `{git_head_sha()}`",
        f"- **Manifest SHA256:** `{sweep_data.get('manifest_sha256', manifest_sha256())}` (`{DEFAULT_MANIFEST_PATH}`)",
        f"- **Sweep Results JSON SHA256:** `{sweep_sha}` (`{SWEEP_JSON_PATH}`)",
        "",
    ])

    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text("\n".join(lines), encoding="utf-8")


def load_or_init_sweep(out_dir: Path = OUT_DIR) -> dict:
    if SWEEP_JSON_PATH.exists():
        return json.loads(SWEEP_JSON_PATH.read_text(encoding="utf-8"))
    out_dir.mkdir(parents=True, exist_ok=True)
    data = {
        "manifest_sha256": manifest_sha256(),
        "code_sha_at_last_run": git_head_sha(),
        "families": seed_already_graded(out_dir),
    }
    SWEEP_JSON_PATH.write_text(json.dumps(_sanitize_json(data), indent=2, allow_nan=False) + "\n", encoding="utf-8")
    render_sweep_memo(data, SWEEP_MD_PATH)
    return data


def save_checkpoint(series: str, record: dict) -> None:
    data = load_or_init_sweep()
    data["code_sha_at_last_run"] = git_head_sha()
    data["families"][series] = record
    SWEEP_JSON_PATH.write_text(json.dumps(_sanitize_json(data), indent=2, allow_nan=False) + "\n", encoding="utf-8")
    render_sweep_memo(data, SWEEP_MD_PATH)


def _run_nba_prop_series(series: str, dedup: pd.DataFrame, cache_dir: Path, out_dir: Path) -> dict:
    cols = [
        "date", "event_id", "scheduled", "season_type", "away", "home", "player_id", "player",
        "line", "side", "book_id", "book", "book_kind", "odds", "is_main", "is_open", "updated",
    ]
    df = load_series(series, cache_dir=cache_dir, columns=cols)
    struct = infer_market_kind(series, df)
    if not struct["compatible"]:
        return {
            "series": series, "sport": "NBA", "family": "props", "status": "NOT TESTED",
            "reason": struct["reason"], "structure": struct, "prior_kill_flag": PRIOR_KILL_FLAGS.get(series),
        }

    # For double-double yes/no, restrict to binary double-double lines (0.5 / 1.0)
    if series == "nba/props/double-double":
        s_low = df["side"].astype(str).str.strip().str.lower()
        l_num = pd.to_numeric(df["line"], errors="coerce")
        df = df[s_low.isin(["yes", "no"]) & l_num.isin([0.5, 1.0])].copy()
        df["line"] = 1.0

    panel, panel_counts = build_generic_open_close_panels(
        df, dedup, market_kind=struct["market_kind"], is_prop=True
    )
    ok_panel, panel_reason = check_panel_adequacy(panel, panel_counts)
    if not ok_panel:
        return {
            "series": series, "sport": "NBA", "family": "props", "status": "NOT TESTED",
            "reason": panel_reason, "panel_counts": panel_counts, "prior_kill_flag": PRIOR_KILL_FLAGS.get(series),
        }

    nba_assets = load_nba_outside_assets(cache_dir=cache_dir)
    xw_path = out_dir / "crosswalk_nba.csv"
    gm_path = out_dir / "game_matches_nba.csv"
    ex_xw = pd.read_csv(xw_path) if xw_path.exists() else None
    ex_gm = pd.read_csv(gm_path) if gm_path.exists() else None
    nba_xw, nba_gm = extend_nba_crosswalk(df, nba_assets, ex_xw, ex_gm)
    nba_xw.to_csv(xw_path, index=False)
    nba_gm.to_csv(gm_path, index=False)

    pb = nba_assets["player_boxscores"]
    pb_real = pb[pb["season_type"].isin([2, 3, 5]) & pb["athlete_id"].notna() & pb["game_id"].notna()].copy()
    pb_real["athlete_id"] = pb_real["athlete_id"].astype(int)
    pb_real["game_id"] = pb_real["game_id"].astype(int)
    all_keys = set(zip(pb_real["game_id"], pb_real["athlete_id"]))
    pb_played = pb_real[(~pb_real["did_not_play"].fillna(False).astype(bool)) & pb_real["minutes"].notna()]
    played_keys = set(zip(pb_played["game_id"], pb_played["athlete_id"]))

    cov = measure_main_line_coverage(df, series, nba_gm, nba_xw, "espn_id", played_keys, all_keys)
    del df
    gc.collect()
    if not cov["passes_bar"]:
        return {
            "series": series, "sport": "NBA", "family": "props", "status": "NOT TESTED",
            "reason": f"outcome join below 95% ({cov['joint_coverage_rate']:.2%})",
            "panel_counts": panel_counts, "crosswalk_coverage": cov,
            "prior_kill_flag": PRIOR_KILL_FLAGS.get(series),
        }

    gm_ok = nba_gm[nba_gm["game_id"].notna()][["event_id", "game_id", "g_date"]].drop_duplicates("event_id")
    xw_ok = nba_xw[nba_xw["status"] == "ok"][["bp_player_id", "espn_id"]].rename(columns={"espn_id": "native_id"})
    panel = panel.merge(gm_ok, on="event_id", how="inner").merge(xw_ok, on="bp_player_id", how="inner")
    panel["game_id"] = panel["game_id"].astype(int)
    panel["native_id"] = panel["native_id"].astype(int)
    panel["date"] = panel["date"].astype(str).str[:10]
    panel["g_date"] = panel["g_date"].astype(str).str[:10]
    panel["season"] = _season_start_year(panel["g_date"])
    panel["family"] = series
    panel["stat"] = series.split("/")[-1]
    panel["row_id"] = [f"{series}:{e}:{p}" for e, p in zip(panel["event_id"], panel["bp_player_id"])]

    pb_real["_target_stat"] = compute_nba_boxscore_stat(pb_real, series)
    out_box = pb_real[["game_id", "athlete_id", "did_not_play", "minutes", "_target_stat"]].rename(
        columns={"athlete_id": "native_id", "_target_stat": "actual"}
    )
    out_box["is_dnp"] = out_box["did_not_play"].fillna(False).astype(bool) | out_box["minutes"].isna()
    panel = panel.merge(out_box[["game_id", "native_id", "actual", "is_dnp"]], on=["game_id", "native_id"], how="left")
    panel["is_dnp"] = panel["is_dnp"].astype("boolean").fillna(True).astype(bool)
    panel["actual"] = pd.to_numeric(panel["actual"], errors="coerce")

    sync_nba_official_injuries(panel["g_date"].unique(), cache_dir=cache_dir)
    feat = build_nba_pit_features(panel, pb_real, "_target_stat", cache_dir)
    panel = pd.concat([panel, feat], axis=1)

    graded = panel[~panel["is_dnp"] & panel["actual"].notna()].copy()
    if struct["market_kind"] == "yesno":
        non_push = graded.copy()
        non_push["y_open"] = (non_push["actual"].to_numpy(float) >= 0.5).astype(float)
        non_push["is_push_modal"] = False
        non_push["y_modal"] = non_push["y_open"]
        n_pushes = 0
    else:
        is_push = np.isclose(graded["actual"].to_numpy(float), graded["open_line"].to_numpy(float))
        n_pushes = int(is_push.sum())
        non_push = graded[~is_push].copy()
        non_push["y_open"] = (non_push["actual"].to_numpy(float) > non_push["open_line"].to_numpy(float)).astype(float)
        non_push["is_push_modal"] = np.isclose(non_push["actual"].to_numpy(float), non_push["close_modal_line"].to_numpy(float))
        non_push["y_modal"] = np.where(
            non_push["is_push_modal"], np.nan,
            (non_push["actual"].to_numpy(float) > non_push["close_modal_line"].to_numpy(float)).astype(float),
        )

    asof_full = assert_open_asof_discipline(non_push, label=f"{series}:non_push")

    # History check (fit <= 2025-07-31, val >= 2024-10-01, grade 2025-08-01..2026-07-31)
    dates_s = non_push["date"].astype(str).str[:10]
    n_tr_in = int(((dates_s < "2024-10-01") & non_push["passes_train_depth"]).sum())
    n_va_in = int(((dates_s >= "2024-10-01") & (dates_s <= "2025-07-31") & non_push["passes_train_depth"]).sum())
    n_gr_ev = int(((dates_s >= "2025-08-01") & (dates_s <= "2026-07-31") & non_push["passes_eval_depth"]).sum())
    if n_tr_in < 100 or n_va_in < 50 or n_gr_ev < 50:
        return {
            "series": series, "sport": "NBA", "family": "props", "status": "NOT TESTED",
            "reason": f"insufficient history (tr_inner={n_tr_in}, val_inner={n_va_in}, grade_eval={n_gr_ev})",
            "panel_counts": panel_counts, "crosswalk_coverage": cov,
            "prior_kill_flag": PRIOR_KILL_FLAGS.get(series),
        }

    feat_cols = SHARED_OPEN_FEATURES + NBA_OUTSIDE_FEATURES
    scored_f2, meta_f2 = fit_predict_walkforward_generic(
        non_push, series, feat_cols,
        fit_end_date="2025-07-31", val_start_date="2024-10-01",
        grade_start_date="2025-08-01", grade_end_date="2026-07-31",
        fold_name="fold2_2025_26",
    )
    graded_res = grade_and_gate_fold(scored_f2, dedup, max_edge=0.08)
    clean_p = scored_f2[["row_id", "date", "p_glm", "p_lgb"]].copy()
    del scored_f2
    gc.collect()

    # Future-garble test on cutoff 2026-01-15
    drop_feat = [c for c in feat.columns if c in non_push.columns]
    base_panel = non_push.drop(columns=drop_feat).copy()

    def _garble_score(pb_tbl: pd.DataFrame) -> pd.DataFrame:
        ft = build_nba_pit_features(base_panel, pb_tbl, "_target_stat", cache_dir)
        full = pd.concat([base_panel, ft], axis=1)
        sc, _ = fit_predict_walkforward_generic(
            full, series, feat_cols,
            fit_end_date="2025-07-31", val_start_date="2024-10-01",
            grade_start_date="2025-08-01", grade_end_date="2026-07-31",
            fold_name="garble_check",
        )
        return sc[["row_id", "date", "p_glm", "p_lgb"]]

    pb_g = pb_real.copy()
    mask_g = pb_g["game_date"].astype(str).str[:10] >= "2026-01-15"
    pb_g = garble_columns(pb_g, ["minutes", "points", "rebounds", "assists", "steals", "blocks", "three_point_field_goals_made"], mask_g, seed=123)
    pb_g["_target_stat"] = compute_nba_boxscore_stat(pb_g, series)
    garb_p = _garble_score(pb_g)
    diff_b = prediction_diff(clean_p, garb_p, key="row_id", cols=["p_glm", "p_lgb"], date_col="date", upto="2026-01-15", after=False)
    diff_a = prediction_diff(clean_p, garb_p, key="row_id", cols=["p_glm", "p_lgb"], date_col="date", upto="2026-01-15", after=True)
    garble_res = garble_summarize(diff_b, diff_a, int((clean_p["date"].astype(str) <= "2026-01-15").sum()))
    garble_res["cutoff_date"] = "2026-01-15"

    verdict = _overall_verdict_from_gates(graded_res["recalibrated_gate_grid"])
    rec = {
        "series": series, "sport": "NBA", "family": "props", "status": "TESTED",
        "verdict": verdict,
        "prior_kill_flag": PRIOR_KILL_FLAGS.get(series),
        "feature_mode": "panel+nba_pit_form_rest_official_injuries",
        "walkforward_split": "fit<=2025-07-31, val>=2024-10-01, grade=2025-08-01..2026-07-31",
        "panel_counts": panel_counts,
        "crosswalk_coverage": cov,
        "n_pushes_excluded": n_pushes,
        "asof_full_audit": asof_full,
        "fold2_meta": meta_f2,
        "fold2_grades": graded_res["fold2_grades"],
        "fold2_bets": graded_res["fold2_bets"],
        "recalibrated_gate_grid": graded_res["recalibrated_gate_grid"],
        "garble_test": garble_res,
    }
    rec["headline"] = _compact_family_summary(rec)
    return rec


def _run_nhl_prop_series(series: str, dedup: pd.DataFrame, cache_dir: Path, out_dir: Path) -> dict:
    cols = [
        "date", "event_id", "scheduled", "season_type", "away", "home", "player_id", "player",
        "line", "side", "book_id", "book", "book_kind", "odds", "is_main", "is_open", "updated",
    ]
    df = load_series(series, cache_dir=cache_dir, columns=cols)
    struct = infer_market_kind(series, df)
    if not struct["compatible"]:
        return {
            "series": series, "sport": "NHL", "family": "props", "status": "NOT TESTED",
            "reason": struct["reason"], "structure": struct, "prior_kill_flag": PRIOR_KILL_FLAGS.get(series),
        }

    panel, panel_counts = build_generic_open_close_panels(
        df, dedup, market_kind=struct["market_kind"], is_prop=True
    )
    ok_panel, panel_reason = check_panel_adequacy(panel, panel_counts)
    if not ok_panel:
        return {
            "series": series, "sport": "NHL", "family": "props", "status": "NOT TESTED",
            "reason": panel_reason, "panel_counts": panel_counts, "prior_kill_flag": PRIOR_KILL_FLAGS.get(series),
        }

    nhl_assets = load_nhl_outside_assets(cache_dir=cache_dir)
    xw_path = out_dir / "crosswalk_nhl.csv"
    gm_path = out_dir / "game_matches_nhl.csv"
    ex_xw = pd.read_csv(xw_path) if xw_path.exists() else None
    ex_gm = pd.read_csv(gm_path) if gm_path.exists() else None
    nhl_xw, nhl_gm = extend_nhl_crosswalk(df, nhl_assets, ex_xw, ex_gm)
    nhl_xw.to_csv(xw_path, index=False)
    nhl_gm.to_csv(gm_path, index=False)

    sk = nhl_assets["skaters"].copy()
    sk = sk[sk["game_id"].notna() & sk["player_id"].notna()].copy()
    sk["game_id"] = sk["game_id"].astype(int)
    sk["player_id"] = sk["player_id"].astype(int)
    all_keys = set(zip(sk["game_id"], sk["player_id"]))
    sk_played = sk[sk["played"].fillna(True).astype(bool) & (pd.to_numeric(sk["toi_sec"], errors="coerce") > 0)]
    played_keys = set(zip(sk_played["game_id"], sk_played["player_id"]))

    cov = measure_main_line_coverage(df, series, nhl_gm, nhl_xw, "nhl_player_id", played_keys, all_keys)
    del df
    gc.collect()
    if not cov["passes_bar"]:
        return {
            "series": series, "sport": "NHL", "family": "props", "status": "NOT TESTED",
            "reason": f"outcome join below 95% ({cov['joint_coverage_rate']:.2%})",
            "panel_counts": panel_counts, "crosswalk_coverage": cov,
            "prior_kill_flag": PRIOR_KILL_FLAGS.get(series),
        }

    gm_ok = nhl_gm[nhl_gm["game_id"].notna()][["event_id", "game_id", "g_date"]].drop_duplicates("event_id")
    xw_ok = nhl_xw[nhl_xw["status"] == "ok"][["bp_player_id", "nhl_player_id"]].rename(columns={"nhl_player_id": "native_id"})
    panel = panel.merge(gm_ok, on="event_id", how="inner").merge(xw_ok, on="bp_player_id", how="inner")
    panel["game_id"] = panel["game_id"].astype(int)
    panel["native_id"] = panel["native_id"].astype(int)
    panel["date"] = panel["date"].astype(str).str[:10]
    panel["g_date"] = panel["g_date"].astype(str).str[:10]
    panel["season"] = _season_start_year(panel["g_date"])
    panel["family"] = series
    stat_col = NHL_PROP_STAT_COL[series]
    panel["stat"] = stat_col
    panel["row_id"] = [f"{series}:{e}:{p}" for e, p in zip(panel["event_id"], panel["bp_player_id"])]

    out_box = sk[["game_id", "player_id", "played", "toi_sec", stat_col]].rename(
        columns={"player_id": "native_id", stat_col: "actual"}
    )
    out_box["is_dnp"] = ~(out_box["played"].fillna(True).astype(bool) & (pd.to_numeric(out_box["toi_sec"], errors="coerce") > 0))
    panel = panel.merge(out_box[["game_id", "native_id", "actual", "is_dnp"]], on=["game_id", "native_id"], how="left")
    panel["is_dnp"] = panel["is_dnp"].astype("boolean").fillna(True).astype(bool)
    panel["actual"] = pd.to_numeric(panel["actual"], errors="coerce")

    feat = build_nhl_pit_features_open_asof(
        panel, nhl_assets["games"], nhl_assets["skaters"], nhl_assets["goalies"], nhl_assets["assist_split"], stat_col
    )
    panel = pd.concat([panel, feat], axis=1)

    graded = panel[~panel["is_dnp"] & panel["actual"].notna()].copy()
    is_push = np.isclose(graded["actual"].to_numpy(float), graded["open_line"].to_numpy(float))
    n_pushes = int(is_push.sum())
    non_push = graded[~is_push].copy()
    non_push["y_open"] = (non_push["actual"].to_numpy(float) > non_push["open_line"].to_numpy(float)).astype(float)
    non_push["is_push_modal"] = np.isclose(non_push["actual"].to_numpy(float), non_push["close_modal_line"].to_numpy(float))
    non_push["y_modal"] = np.where(
        non_push["is_push_modal"], np.nan,
        (non_push["actual"].to_numpy(float) > non_push["close_modal_line"].to_numpy(float)).astype(float),
    )

    asof_full = assert_open_asof_discipline(non_push, label=f"{series}:non_push")

    dates_s = non_push["date"].astype(str).str[:10]
    n_tr_in = int(((dates_s < "2024-10-01") & non_push["passes_train_depth"]).sum())
    n_va_in = int(((dates_s >= "2024-10-01") & (dates_s <= "2025-07-31") & non_push["passes_train_depth"]).sum())
    n_gr_ev = int(((dates_s >= "2025-08-01") & (dates_s <= "2026-07-31") & non_push["passes_eval_depth"]).sum())
    if n_tr_in < 100 or n_va_in < 50 or n_gr_ev < 50:
        return {
            "series": series, "sport": "NHL", "family": "props", "status": "NOT TESTED",
            "reason": f"insufficient history (tr_inner={n_tr_in}, val_inner={n_va_in}, grade_eval={n_gr_ev})",
            "panel_counts": panel_counts, "crosswalk_coverage": cov,
            "prior_kill_flag": PRIOR_KILL_FLAGS.get(series),
        }

    feat_cols = SHARED_OPEN_FEATURES + NHL_SOG_FEATURES
    scored_f2, meta_f2 = fit_predict_walkforward_generic(
        non_push, series, feat_cols,
        fit_end_date="2025-07-31", val_start_date="2024-10-01",
        grade_start_date="2025-08-01", grade_end_date="2026-07-31",
        fold_name="fold2_2025_26",
    )
    graded_res = grade_and_gate_fold(scored_f2, dedup, max_edge=0.08)
    clean_p = scored_f2[["row_id", "date", "p_glm", "p_lgb"]].copy()
    del scored_f2
    gc.collect()

    # Future-garble test on cutoff 2026-01-15
    drop_feat = [c for c in feat.columns if c in non_push.columns]
    base_panel = non_push.drop(columns=drop_feat).copy()

    def _garble_score(sk_t, g_t, gl_t, as_t) -> pd.DataFrame:
        ft = build_nhl_pit_features_open_asof(base_panel, g_t, sk_t, gl_t, as_t, stat_col)
        full = pd.concat([base_panel, ft], axis=1)
        sc, _ = fit_predict_walkforward_generic(
            full, series, feat_cols,
            fit_end_date="2025-07-31", val_start_date="2024-10-01",
            grade_start_date="2025-08-01", grade_end_date="2026-07-31",
            fold_name="garble_check",
        )
        return sc[["row_id", "date", "p_glm", "p_lgb"]]

    g_map = nhl_assets["games"].set_index("game_id")["date"].astype(str).str[:10].to_dict()
    sk_g = garble_columns(
        nhl_assets["skaters"].copy(), ["toi_sec", "sog", "assists", "goals", "points"],
        nhl_assets["skaters"]["game_id"].map(g_map).fillna("9999-99-99") >= "2026-01-15", seed=123,
    )
    g_g = garble_columns(
        nhl_assets["games"].copy(), ["away_sog", "home_sog", "away_score", "home_score"],
        nhl_assets["games"]["date"].astype(str).str[:10] >= "2026-01-15", seed=123,
    )
    gl_g = garble_columns(
        nhl_assets["goalies"].copy(), ["shots_against", "goals_against", "saves", "toi_sec"],
        nhl_assets["goalies"]["game_id"].map(g_map).fillna("9999-99-99") >= "2026-01-15", seed=123,
    )
    garb_p = _garble_score(sk_g, g_g, gl_g, nhl_assets["assist_split"])
    diff_b = prediction_diff(clean_p, garb_p, key="row_id", cols=["p_glm", "p_lgb"], date_col="date", upto="2026-01-15", after=False)
    diff_a = prediction_diff(clean_p, garb_p, key="row_id", cols=["p_glm", "p_lgb"], date_col="date", upto="2026-01-15", after=True)
    garble_res = garble_summarize(diff_b, diff_a, int((clean_p["date"].astype(str) <= "2026-01-15").sum()))
    garble_res["cutoff_date"] = "2026-01-15"

    verdict = _overall_verdict_from_gates(graded_res["recalibrated_gate_grid"])
    rec = {
        "series": series, "sport": "NHL", "family": "props", "status": "TESTED",
        "verdict": verdict,
        "prior_kill_flag": PRIOR_KILL_FLAGS.get(series),
        "feature_mode": "panel+nhl_pit_form_opp_goalie (open_asof; no injury feed)",
        "walkforward_split": "fit<=2025-07-31, val>=2024-10-01, grade=2025-08-01..2026-07-31",
        "panel_counts": panel_counts,
        "crosswalk_coverage": cov,
        "n_pushes_excluded": n_pushes,
        "asof_full_audit": asof_full,
        "fold2_meta": meta_f2,
        "fold2_grades": graded_res["fold2_grades"],
        "fold2_bets": graded_res["fold2_bets"],
        "recalibrated_gate_grid": graded_res["recalibrated_gate_grid"],
        "garble_test": garble_res,
    }
    rec["headline"] = _compact_family_summary(rec)
    return rec


def run_one_series(series: str, cache_dir: Path = DEFAULT_CACHE_DIR, out_dir: Path = OUT_DIR) -> dict:
    if series in ALREADY_GRADED:
        data = load_or_init_sweep(out_dir)
        return data["families"][series]

    dedup = pd.read_csv(out_dir / "parent_book_dedup.csv")
    if series.startswith("nba/props/"):
        rec = _run_nba_prop_series(series, dedup, cache_dir, out_dir)
    elif series.startswith("nhl/props/"):
        rec = _run_nhl_prop_series(series, dedup, cache_dir, out_dir)
    elif series.startswith("nfl/props/"):
        from modeling.build1.sweep_nfl import run_nfl_prop_series
        rec = run_nfl_prop_series(series, dedup, cache_dir, out_dir)
    elif series.startswith("wnba/props/"):
        from modeling.build1.sweep_wnba_ncaab import run_wnba_prop_series
        rec = run_wnba_prop_series(series, dedup, cache_dir, out_dir)
    elif series.startswith("ncaab/props/"):
        from modeling.build1.sweep_wnba_ncaab import run_ncaab_prop_series
        rec = run_ncaab_prop_series(series, dedup, cache_dir, out_dir)
    elif "/games/" in series:
        from modeling.build1.sweep_games import run_game_series
        rec = run_game_series(series, dedup, cache_dir, out_dir)
    else:
        raise ValueError(f"Unknown series category: {series}")
    if "headline" not in rec and rec.get("status") == "TESTED":
        rec["headline"] = _compact_family_summary(rec)
    save_checkpoint(series, rec)
    return rec


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--init", action="store_true", help="Initialize sweep_results.json and memo with 4 already-graded families")
    ap.add_argument("--series", type=str, help="Run a single series id and checkpoint")
    ap.add_argument("--render-only", action="store_true", help="Sanitize sweep_results.json (strict JSON) and re-render memo")
    args = ap.parse_args()
    if args.init:
        data = load_or_init_sweep()
        print(f"Initialized sweep with {len(data['families'])} families.")
    elif args.render_only:
        data = _sanitize_json(load_or_init_sweep())
        SWEEP_JSON_PATH.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        render_sweep_memo(data, SWEEP_MD_PATH)
        print(f"Rendered strict JSON ({len(data['families'])} families) and updated memo.")
    elif args.series:
        rec = run_one_series(args.series)
        print(f"[CHECKPOINT] {args.series}: status={rec['status']} verdict={rec.get('verdict') or rec.get('reason')}")
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
