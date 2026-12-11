"""grade.py: Evaluate RES-13 availability predictions against pre-registered bars.

Produces:
- results.json (complete evaluation payload with all metrics, counts, and n's)
- true_positives.json (list of true-positive player-games for Phase 2)
- grade_summary.md (markdown summary report)
"""

from __future__ import annotations

import argparse
import datetime
import json
import math
import os
from collections import defaultdict
from typing import Any, Optional

import numpy as np
import pandas as pd
import scipy.stats

from common import minutes_to_float, norm_name


_EPS = 1e-6
ABSTENTION_THRESHOLD = 0.339


def cr1_paired_t_test(
    diffs: list[float] | np.ndarray,
    clusters: list[Any] | np.ndarray,
) -> dict[str, float]:
    """CR1 cluster-robust one-sided t-test for paired differences.

    diffs: paired differences d_i = LL_climatology - LL_model (positive = model better)
    clusters: cluster identifiers (e.g. game_date)
    Returns: dict with mean_diff, se, t_stat, df, p_value
    """
    df_temp = pd.DataFrame({"diff": diffs, "cluster": clusters})
    N = len(df_temp)
    mean_diff = float(df_temp["diff"].mean())

    cluster_stats = df_temp.groupby("cluster")["diff"].agg(["sum", "count"]).reset_index()
    G = len(cluster_stats)
    if G <= 1 or N <= 1:
        return {
            "mean_diff": mean_diff,
            "se": 0.0,
            "t_stat": 0.0,
            "df": max(G - 1, 0),
            "p_value": 1.0,
        }

    # u_g = S_g - mean * n_g
    u_g = cluster_stats["sum"] - mean_diff * cluster_stats["count"]
    var_sum = (G / (G - 1)) * float((u_g ** 2).sum())
    var_mean = var_sum / (N ** 2)
    se = math.sqrt(max(var_mean, 0.0))

    if se > 0:
        t_stat = mean_diff / se
        p_value = float(scipy.stats.t.sf(t_stat, df=G - 1))
    else:
        t_stat = 0.0
        p_value = 1.0 if mean_diff <= 0 else 0.0

    return {
        "mean_diff": mean_diff,
        "se": se,
        "t_stat": t_stat,
        "df": G - 1,
        "p_value": p_value,
    }


def cr1_mean_ci(
    values: list[float] | np.ndarray,
    clusters: list[Any] | np.ndarray,
    alpha: float = 0.05,
) -> dict[str, float]:
    """CR1 cluster-robust 95% confidence interval for the mean."""
    df_temp = pd.DataFrame({"val": values, "cluster": clusters})
    N = len(df_temp)
    if N == 0:
        return {
            "mean": 0.0,
            "se": 0.0,
            "ci_lower": 0.0,
            "ci_upper": 0.0,
            "df": 0,
        }
    mean_val = float(df_temp["val"].mean())
    cluster_stats = df_temp.groupby("cluster")["val"].agg(["sum", "count"]).reset_index()
    G = len(cluster_stats)
    if G <= 1 or N <= 1:
        return {
            "mean": mean_val,
            "se": 0.0,
            "ci_lower": mean_val,
            "ci_upper": mean_val,
            "df": max(G - 1, 0),
        }

    u_g = cluster_stats["sum"] - mean_val * cluster_stats["count"]
    var_sum = (G / (G - 1)) * float((u_g ** 2).sum())
    var_mean = var_sum / (N ** 2)
    se = math.sqrt(max(var_mean, 0.0))

    df_val = G - 1
    t_crit = float(scipy.stats.t.ppf(1.0 - alpha / 2.0, df=df_val))
    ci_lower = mean_val - t_crit * se
    ci_upper = mean_val + t_crit * se

    return {
        "mean": mean_val,
        "se": se,
        "ci_lower": ci_lower,
        "ci_upper": ci_upper,
        "df": df_val,
    }


def load_answers(answers_jsonl: str) -> dict[str, dict[str, Any]]:
    """Load answers JSONL file, keyed by frame_key ('player|game_id')."""
    answers = {}
    if not os.path.exists(answers_jsonl):
        return answers
    with open(answers_jsonl, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            key = rec.get("frame_key")
            if key:
                answers[key] = rec
    return answers


def load_phase2_signals(answers_items_jsonl: str) -> dict[str, str]:
    """Load phase 2 item answers to find earliest signal date per frame_key.

    Signal date is earliest item date where P_sit >= 0.50.
    """
    if not os.path.exists(answers_items_jsonl):
        return {}
    signals: dict[str, list[tuple[str, float]]] = {}
    with open(answers_items_jsonl, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            f_key = rec.get("frame_key")
            item_date = rec.get("item_date")
            p_sit = rec.get("p_sit")
            if f_key and item_date and p_sit is not None:
                if f_key not in signals:
                    signals[f_key] = []
                signals[f_key].append((item_date, float(p_sit)))

    earliest_sig: dict[str, str] = {}
    for f_key, items in signals.items():
        sit_items = [d for d, p in items if p >= 0.50]
        if sit_items:
            sit_items.sort()
            earliest_sig[f_key] = sit_items[0]
    return earliest_sig


def run_grading(
    frame_csv: str = "frame_primary.csv",
    answers_jsonl: str = "answers.jsonl",
    officials_parquet: str = "officials.parquet",
    boxscores_csv: str = "data/player_boxscores_master.csv",
    phase2_jsonl: str = "answers_items.jsonl",
    output_dir: str = ".",
    et_dates_csv: str = "data/game_et_dates.csv",
) -> dict[str, Any]:
    """Execute complete RES-13 evaluation per pre-registration §§4-6."""
    if not os.path.exists(frame_csv):
        raise FileNotFoundError(f"Frame CSV not found: {frame_csv}")
    if not os.path.exists(boxscores_csv):
        raise FileNotFoundError(f"Boxscores CSV not found: {boxscores_csv}")

    df_frame = pd.read_csv(frame_csv)
    n_primary_total = len(df_frame)

    answers = load_answers(answers_jsonl)
    phase2_signals = load_phase2_signals(phase2_jsonl)

    # Load game_et_dates mapping
    et_map: dict[str, tuple[str, str]] = {}
    if os.path.exists(et_dates_csv):
        df_et = pd.read_csv(et_dates_csv, low_memory=False)
        for _, r in df_et.iterrows():
            gid = str(r["game_id"])
            et_map[gid] = (str(r["et_date"]), str(r["master_date"]))

    # Load boxscores
    df_box = pd.read_csv(boxscores_csv, low_memory=False)
    df_box = df_box[df_box["season_type"].astype(str).str.contains("Regular", na=False)].copy()
    df_box["norm_name"] = df_box["name"].map(norm_name)
    df_box["float_minutes"] = df_box["minutes"].map(minutes_to_float)
    df_box["float_points"] = pd.to_numeric(df_box["points"], errors="coerce").fillna(0.0)
    df_box["float_fga"] = pd.to_numeric(df_box["field_goals_attempted"], errors="coerce").fillna(0.0)
    df_box["float_fta"] = pd.to_numeric(df_box["free_throws_attempted"], errors="coerce").fillna(0.0)
    df_box["float_ast"] = pd.to_numeric(df_box["assists"], errors="coerce").fillna(0.0)
    df_box["played_bool"] = (df_box["played"] is True) | (df_box["played"] == 1) | (df_box["played"].astype(str).str.lower() == "true")

    # Map (et_date, master_date, game_id) order key via game_et_dates.csv
    gids_box = df_box["game_id"].astype(str)
    df_box["game_id_str"] = gids_box
    if et_map:
        df_box["et_date"] = gids_box.map(lambda g: et_map[g][0] if g in et_map else None).fillna(df_box["date"].astype(str))
        df_box["master_date"] = gids_box.map(lambda g: et_map[g][1] if g in et_map else None).fillna(df_box["date"].astype(str))
    else:
        df_box["et_date"] = df_box["date"].astype(str)
        df_box["master_date"] = df_box["date"].astype(str)
    df_box["order_key"] = list(zip(df_box["et_date"], df_box["master_date"], df_box["game_id_str"]))

    # Map box outcomes: (norm_name, game_id) -> row dict
    box_lookup = {}
    for r in df_box.itertuples():
        box_lookup[(r.norm_name, str(r.game_id))] = {
            "played": r.played_bool,
            "minutes": r.float_minutes,
            "points": r.float_points,
            "fga": r.float_fga,
            "fta": r.float_fta,
            "ast": r.float_ast,
            "team_abbr": str(r.team_abbr),
        }

    # Officials
    officials_lookup: dict[tuple[str, str], dict[str, Any]] = {}
    if os.path.exists(officials_parquet):
        df_off = pd.read_parquet(officials_parquet)
        df_off["norm_name"] = df_off["player"].map(norm_name)
        # Sort by report_ts_et
        df_off = df_off.sort_values("report_ts_et")
        for (p_norm, g_date), grp in df_off.groupby(["norm_name", "game_date"]):
            # Final status: last report before g_date 23:59 ET
            cutoff = pd.Timestamp(f"{g_date} 23:59:59", tz="America/New_York")
            valid = grp[grp["report_ts_et"] <= cutoff]
            final_status = valid.iloc[-1]["status"] if not valid.empty else None

            # First Out ts
            out_rows = grp[grp["status"].astype(str).str.lower() == "out"]
            first_out_ts = out_rows.iloc[0]["report_ts_et"] if not out_rows.empty else None

            officials_lookup[(p_norm, str(g_date))] = {
                "final_status": final_status,
                "first_out_ts": first_out_ts,
            }

    # Match primary frame with answers and outcomes
    matched_cases = []
    n_abstentions = 0

    for row in df_frame.itertuples():
        player = str(row.player)
        p_norm = norm_name(player)
        gid = str(row.game_id)
        g_date = str(row.game_date)
        f_key = f"{player}|{gid}"

        ans = answers.get(f_key)
        abstained = True
        p_sit = None
        if ans and not ans.get("abstained", False) and ans.get("p_sit") is not None:
            abstained = False
            p_sit = float(ans["p_sit"])

        if abstained:
            n_abstentions += 1

        b_info = box_lookup.get((p_norm, gid), {})
        is_sit = not b_info.get("played", False)

        off_info = officials_lookup.get((p_norm, g_date), {})

        matched_cases.append({
            "player": player,
            "norm_name": p_norm,
            "rotowire_id": getattr(row, "rotowire_id", None),
            "game_id": gid,
            "game_date": g_date,
            "team_abbr": getattr(row, "team_abbr", ""),
            "matchup": getattr(row, "matchup", ""),
            "item_date": str(row.item_date),
            "frame_key": f_key,
            "abstained": abstained,
            "p_sit": p_sit,
            "realized_sit": 1 if is_sit else 0,
            "final_official_status": off_info.get("final_status"),
            "first_out_ts": off_info.get("first_out_ts"),
        })

    df_cases = pd.DataFrame(matched_cases)
    abstention_rate = n_abstentions / n_primary_total if n_primary_total > 0 else 0.0
    is_excess_abstentions = abstention_rate > ABSTENTION_THRESHOLD

    # Filter to non-abstained for scoring
    scored_cases = df_cases[~df_cases["abstained"]].copy()
    n_classified = len(scored_cases)

    # ----------------------------------------------------
    # Claim (a) — Binary accuracy vs climatology
    # ----------------------------------------------------
    if n_classified > 0:
        clim_rate = float(scored_cases["realized_sit"].mean())
        p_clim_clip = min(max(clim_rate, _EPS), 1.0 - _EPS)
        clim_ll_series = -(
            scored_cases["realized_sit"] * math.log(p_clim_clip)
            + (1 - scored_cases["realized_sit"]) * math.log(1.0 - p_clim_clip)
        )
        clim_log_loss = float(clim_ll_series.mean())

        p_mod_clip = scored_cases["p_sit"].clip(_EPS, 1.0 - _EPS)
        scored_cases["ll_model"] = -(
            scored_cases["realized_sit"] * np.log(p_mod_clip)
            + (1 - scored_cases["realized_sit"]) * np.log(1.0 - p_mod_clip)
        )
        scored_cases["ll_clim"] = clim_ll_series
        scored_cases["ll_diff"] = scored_cases["ll_clim"] - scored_cases["ll_model"]

        model_log_loss = float(scored_cases["ll_model"].mean())
        calib_gain = clim_log_loss - model_log_loss

        cr1_test = cr1_paired_t_test(scored_cases["ll_diff"].values, scored_cases["game_date"].values)

        # Sit calls at 0.50
        sit_calls_50 = scored_cases[scored_cases["p_sit"] >= 0.50]
        n_sit_calls_50 = len(sit_calls_50)
        tp_50 = int(sit_calls_50["realized_sit"].sum())
        total_sits = int(scored_cases["realized_sit"].sum())

        precision_50 = tp_50 / n_sit_calls_50 if n_sit_calls_50 > 0 else 0.0
        recall_50 = tp_50 / total_sits if total_sits > 0 else 0.0

        # Sit calls at 0.80 (descriptive)
        sit_calls_80 = scored_cases[scored_cases["p_sit"] >= 0.80]
        n_sit_calls_80 = len(sit_calls_80)
        tp_80 = int(sit_calls_80["realized_sit"].sum())
        precision_80 = tp_80 / n_sit_calls_80 if n_sit_calls_80 > 0 else 0.0
        recall_80 = tp_80 / total_sits if total_sits > 0 else 0.0
    else:
        clim_rate = 0.0
        clim_log_loss = 0.0
        model_log_loss = 0.0
        calib_gain = 0.0
        cr1_test = {"mean_diff": 0.0, "se": 0.0, "t_stat": 0.0, "df": 0, "p_value": 1.0}
        n_sit_calls_50 = 0
        tp_50 = 0
        precision_50 = 0.0
        recall_50 = 0.0
        n_sit_calls_80 = 0
        tp_80 = 0
        precision_80 = 0.0
        recall_80 = 0.0
        total_sits = 0

    # Claim (a) Verdict
    if is_excess_abstentions or n_classified < 300 or n_sit_calls_50 < 100:
        claim_a_verdict = "UNMEASURABLE"
    elif calib_gain < 0.000 or precision_50 <= clim_rate:
        claim_a_verdict = "KILL"
    elif (
        precision_50 >= clim_rate + 0.15
        and recall_50 >= 0.25
        and calib_gain >= 0.010
        and cr1_test["p_value"] < 0.05
    ):
        claim_a_verdict = "PASS"
    else:
        claim_a_verdict = "FAIL"

    # ----------------------------------------------------
    # Claim (b) — Lead time
    # ----------------------------------------------------
    # True positives at P_sit >= 0.50
    tp_cases = scored_cases[(scored_cases["p_sit"] >= 0.50) & (scored_cases["realized_sit"] == 1)].copy()
    n_tp = len(tp_cases)

    # Save true positives for Phase 2 classification
    tp_list = [
        {
            "player": r.player,
            "rotowire_id": r.rotowire_id,
            "game_id": r.game_id,
            "game_date": r.game_date,
            "team_abbr": r.team_abbr,
            "matchup": r.matchup,
        }
        for r in tp_cases.itertuples()
    ]
    tp_out_path = os.path.join(output_dir, "true_positives.json")
    with open(tp_out_path, "w", encoding="utf-8") as f:
        json.dump(tp_list, f, indent=2)

    lead_days_list = []
    no_official_out_count = 0
    tp_with_lead_records = []

    for r in tp_cases.itertuples():
        f_key = r.frame_key
        # Signal date: phase 2 earliest sit call date or fallback primary item date
        sig_date_str = phase2_signals.get(f_key, r.item_date)
        sig_date = datetime.date.fromisoformat(sig_date_str)

        if pd.isna(r.first_out_ts) or r.first_out_ts is None:
            no_official_out_count += 1
            tp_with_lead_records.append((r, None))
        else:
            first_out_date = r.first_out_ts.date()
            lead = (first_out_date - sig_date).days
            lead_days_list.append(lead)
            tp_with_lead_records.append((r, lead))

    n_lead_eval = len(lead_days_list)
    if n_lead_eval > 0:
        share_lead_ge_1 = sum(1 for d in lead_days_list if d >= 1) / n_lead_eval
        median_lead = float(np.median(lead_days_list))
        mean_lead = float(np.mean(lead_days_list))
    else:
        share_lead_ge_1 = 0.0
        median_lead = 0.0
        mean_lead = 0.0

    if is_excess_abstentions or n_tp < 100:
        claim_b_verdict = "UNMEASURABLE"
    elif median_lead <= 0 and share_lead_ge_1 < 0.25:
        claim_b_verdict = "KILL"
    elif share_lead_ge_1 >= 0.50 and median_lead >= 1.0:
        claim_b_verdict = "PASS"
    else:
        claim_b_verdict = "FAIL"

    # ----------------------------------------------------
    # Claim (c) — Absorber effect
    # ----------------------------------------------------
    # Pre-build player baseline history from df_box (played == True regular season games)
    print("Computing absorber baselines across regular season boxscores...")
    df_box_sorted = df_box.sort_values(["et_date", "master_date", "game_id_str"])
    df_played = df_box_sorted[df_box_sorted["played_bool"]].copy()

    # Pre-group played games by norm_name: list of (order_key, date, minutes, points, fga, fta, ast)
    player_history: dict[str, list[dict[str, Any]]] = {}
    for r in df_played.itertuples():
        if r.norm_name not in player_history:
            player_history[r.norm_name] = []
        player_history[r.norm_name].append({
            "order_key": r.order_key,
            "et_date": str(r.et_date),
            "master_date": str(r.master_date),
            "date": str(r.et_date),
            "minutes": r.float_minutes,
            "points": r.float_points,
            "fga": r.float_fga,
            "fta": r.float_fta,
            "ast": r.float_ast,
        })

    # Early-flagged sit player-games: true positives with lead >= 1
    early_flagged_keys = set()
    for r, lead in tp_with_lead_records:
        if lead is not None and lead >= 1:
            early_flagged_keys.add((r.norm_name, r.game_id))

    # Identify all confirmed sits in games covered by primary window
    # Sitter = archive player with final official status Out AND realized DNP
    from build_frame import WINDOW_START, WINDOW_END
    df_box_window = df_box[(df_box["et_date"] >= WINDOW_START) & (df_box["et_date"] <= WINDOW_END)].copy()

    # Filter to archive players
    archive_norm_names = set(df_frame["player"].map(norm_name).unique())
    archive_box = df_box_window[df_box_window["norm_name"].isin(archive_norm_names)].copy()

    # Confirmed sits: played != True and final official status == Out
    confirmed_sits = []
    for r in archive_box.itertuples():
        if not r.played_bool:
            off = officials_lookup.get((r.norm_name, str(r.et_date)))
            if off and str(off.get("final_status", "")).lower() == "out":
                is_early = (r.norm_name, str(r.game_id)) in early_flagged_keys
                confirmed_sits.append({
                    "sitter": r.name,
                    "sitter_norm": r.norm_name,
                    "game_id": str(r.game_id),
                    "game_date": str(r.et_date),
                    "master_date": str(r.master_date),
                    "order_key": r.order_key,
                    "team_abbr": str(r.team_abbr),
                    "is_early": is_early,
                })

    print(f"Total confirmed sits: {len(confirmed_sits)} (Early flagged: {sum(1 for s in confirmed_sits if s['is_early'])})")

    # For each confirmed sit, find top 3 absorbers
    # Absorber: teammate in game g who played, baseline minutes >= 15.0 (over last 8 played games before g)
    early_absorbers = []
    all_absorbers = []

    # Map game_id -> list of played teammates by team_abbr
    played_by_game_team: dict[tuple[str, str], list[Any]] = defaultdict(list)
    for r in df_box_window[df_box_window["played_bool"]].itertuples():
        played_by_game_team[(str(r.game_id), str(r.team_abbr))].append(r)

    for sit in confirmed_sits:
        gid = sit["game_id"]
        team = sit["team_abbr"]
        g_date = sit["game_date"]
        g_order_key = sit["order_key"]
        sitter_norm = sit["sitter_norm"]
        is_early = sit["is_early"]

        teammates = played_by_game_team.get((gid, team), [])
        candidates = []

        for tm in teammates:
            if tm.norm_name == sitter_norm:
                continue
            hist = player_history.get(tm.norm_name, [])
            prior_played = [h for h in hist if h["order_key"] < g_order_key]
            if not prior_played:
                continue
            window = prior_played[-8:]
            base_min = sum(h["minutes"] for h in window) / len(window)
            if base_min >= 15.0:
                base_pts = sum(h["points"] for h in window) / len(window)
                base_fga = sum(h["fga"] for h in window) / len(window)
                base_fta = sum(h["fta"] for h in window) / len(window)
                base_ast = sum(h["ast"] for h in window) / len(window)
                candidates.append({
                    "player": tm.name,
                    "norm_name": tm.norm_name,
                    "base_min": base_min,
                    "base_pts": base_pts,
                    "base_fga": base_fga,
                    "base_fta": base_fta,
                    "base_ast": base_ast,
                    "real_min": tm.float_minutes,
                    "real_pts": tm.float_points,
                    "real_fga": tm.float_fga,
                    "real_fta": tm.float_fta,
                    "real_ast": tm.float_ast,
                })

        candidates.sort(key=lambda x: x["base_min"], reverse=True)
        top3 = candidates[:3]

        for ab in top3:
            min_delta = ab["real_min"] - ab["base_min"]
            pts_delta = ab["real_pts"] - ab["base_pts"]

            base_usage = (
                (ab["base_fga"] + 0.44 * ab["base_fta"] + ab["base_ast"]) / ab["base_min"] * 36.0
                if ab["base_min"] > 0
                else 0.0
            )
            real_usage = (
                (ab["real_fga"] + 0.44 * ab["real_fta"] + ab["real_ast"]) / ab["real_min"] * 36.0
                if ab["real_min"] > 0
                else 0.0
            )
            usage_delta = real_usage - base_usage

            obs = {
                "game_date": g_date,
                "game_id": gid,
                "team_abbr": team,
                "sitter": sit["sitter"],
                "absorber": ab["player"],
                "baseline_minutes": ab["base_min"],
                "realized_minutes": ab["real_min"],
                "minutes_delta": min_delta,
                "points_delta": pts_delta,
                "usage_delta": usage_delta,
            }
            all_absorbers.append(obs)
            if is_early:
                early_absorbers.append(obs)

    n_early_abs = len(early_absorbers)
    n_all_abs = len(all_absorbers)

    # Clustered stats for early-flagged absorbers
    if n_early_abs > 0:
        early_dates = [o["game_date"] for o in early_absorbers]
        early_min_deltas = [o["minutes_delta"] for o in early_absorbers]
        early_pts_deltas = [o["points_delta"] for o in early_absorbers]
        early_usage_deltas = [o["usage_delta"] for o in early_absorbers]

        early_min_ci = cr1_mean_ci(early_min_deltas, early_dates)
        early_pts_ci = cr1_mean_ci(early_pts_deltas, early_dates)
        early_usage_mean = float(np.mean(early_usage_deltas))
    else:
        early_min_ci = {"mean": 0.0, "se": 0.0, "ci_lower": 0.0, "ci_upper": 0.0, "df": 0}
        early_pts_ci = {"mean": 0.0, "se": 0.0, "ci_lower": 0.0, "ci_upper": 0.0, "df": 0}
        early_usage_mean = 0.0

    # Clustered stats for all confirmed sits absorbers (selection check)
    if n_all_abs > 0:
        all_dates = [o["game_date"] for o in all_absorbers]
        all_min_deltas = [o["minutes_delta"] for o in all_absorbers]
        all_pts_deltas = [o["points_delta"] for o in all_absorbers]
        all_usage_deltas = [o["usage_delta"] for o in all_absorbers]

        all_min_ci = cr1_mean_ci(all_min_deltas, all_dates)
        all_pts_ci = cr1_mean_ci(all_pts_deltas, all_dates)
        all_usage_mean = float(np.mean(all_usage_deltas))
    else:
        all_min_ci = {"mean": 0.0, "se": 0.0, "ci_lower": 0.0, "ci_upper": 0.0, "df": 0}
        all_pts_ci = {"mean": 0.0, "se": 0.0, "ci_lower": 0.0, "ci_upper": 0.0, "df": 0}
        all_usage_mean = 0.0

    # Claim (c) Verdict
    if is_excess_abstentions or n_early_abs < 100:
        claim_c_verdict = "UNMEASURABLE"
    elif early_min_ci["ci_upper"] < 0:
        claim_c_verdict = "KILL"
    elif (
        early_min_ci["mean"] >= 2.0
        and early_min_ci["ci_lower"] > 0
        and early_pts_ci["mean"] > 0
        and early_pts_ci["ci_lower"] > 0
    ):
        claim_c_verdict = "PASS"
    else:
        claim_c_verdict = "FAIL"

    # Assemble comprehensive results dict
    results = {
        "metadata": {
            "evaluation_ts": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "n_primary_cases": n_primary_total,
            "n_abstentions": n_abstentions,
            "abstention_rate": round(abstention_rate, 4),
            "is_excess_abstentions": is_excess_abstentions,
            "n_classified": n_classified,
        },
        "verdicts": {
            "claim_a_binary_accuracy": claim_a_verdict,
            "claim_b_lead_time": claim_b_verdict,
            "claim_c_absorber_effect": claim_c_verdict,
            "claim_b_market_move": "UNMEASURABLE (not attempted; see memo)",
            "claim_c_price_capture": "UNMEASURABLE (not attempted; see memo)",
        },
        "claim_a": {
            "n_classified": n_classified,
            "realized_sits_total": total_sits,
            "climatology_rate": round(clim_rate, 4),
            "climatology_log_loss": round(clim_log_loss, 4),
            "model_log_loss": round(model_log_loss, 4),
            "calibration_gain_nats": round(calib_gain, 4),
            "cr1_one_sided_test": {
                "mean_diff": round(cr1_test["mean_diff"], 4),
                "se": round(cr1_test["se"], 4),
                "t_stat": round(cr1_test["t_stat"], 4),
                "df": cr1_test["df"],
                "p_value": round(cr1_test["p_value"], 5),
            },
            "operating_point_p50": {
                "threshold": 0.50,
                "n_calls": n_sit_calls_50,
                "true_positives": tp_50,
                "precision": round(precision_50, 4),
                "recall": round(recall_50, 4),
                "precision_bar": round(clim_rate + 0.15, 4),
                "precision_passed": bool(precision_50 >= clim_rate + 0.15),
                "recall_passed": bool(recall_50 >= 0.25),
            },
            "operating_point_p80_descriptive": {
                "threshold": 0.80,
                "n_calls": n_sit_calls_80,
                "true_positives": tp_80,
                "precision": round(precision_80, 4),
                "recall": round(recall_80, 4),
            },
            "verdict": claim_a_verdict,
        },
        "claim_b": {
            "n_true_positives": n_tp,
            "n_evaluated_with_official_out": n_lead_eval,
            "no_official_out_count": no_official_out_count,
            "share_lead_ge_1_day": round(share_lead_ge_1, 4),
            "median_lead_days": median_lead,
            "mean_lead_days": round(mean_lead, 4),
            "lead_days_distribution": {
                "<=0": sum(1 for d in lead_days_list if d <= 0),
                "1": sum(1 for d in lead_days_list if d == 1),
                "2": sum(1 for d in lead_days_list if d == 2),
                ">=3": sum(1 for d in lead_days_list if d >= 3),
            },
            "verdict": claim_b_verdict,
        },
        "claim_c": {
            "early_flagged": {
                "n_absorber_observations": n_early_abs,
                "minutes_delta_mean": round(early_min_ci["mean"], 4),
                "minutes_delta_se": round(early_min_ci["se"], 4),
                "minutes_delta_95_ci": [round(early_min_ci["ci_lower"], 4), round(early_min_ci["ci_upper"], 4)],
                "points_delta_mean": round(early_pts_ci["mean"], 4),
                "points_delta_se": round(early_pts_ci["se"], 4),
                "points_delta_95_ci": [round(early_pts_ci["ci_lower"], 4), round(early_pts_ci["ci_upper"], 4)],
                "usage_delta_mean": round(early_usage_mean, 4),
            },
            "all_confirmed_sits_selection_check": {
                "n_absorber_observations": n_all_abs,
                "minutes_delta_mean": round(all_min_ci["mean"], 4),
                "minutes_delta_se": round(all_min_ci["se"], 4),
                "minutes_delta_95_ci": [round(all_min_ci["ci_lower"], 4), round(all_min_ci["ci_upper"], 4)],
                "points_delta_mean": round(all_pts_ci["mean"], 4),
                "points_delta_se": round(all_pts_ci["se"], 4),
                "points_delta_95_ci": [round(all_pts_ci["ci_lower"], 4), round(all_pts_ci["ci_upper"], 4)],
                "usage_delta_mean": round(all_usage_mean, 4),
            },
            "verdict": claim_c_verdict,
        },
    }

    # Write results.json
    results_path = os.path.join(output_dir, "results.json")
    with open(results_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    # Write grade_summary.md
    summary_path = os.path.join(output_dir, "grade_summary.md")
    with open(summary_path, "w", encoding="utf-8") as f:
        f.write("# RES-13 Prose Binary Availability Test — Grade Summary\n\n")
        f.write(f"- **Evaluated at:** `{results['metadata']['evaluation_ts']}`\n")
        f.write(f"- **Primary Cases:** {n_primary_total} | **Abstentions:** {n_abstentions} ({abstention_rate:.2%})\n\n")
        f.write("## Overall Verdicts\n\n")
        f.write("| Claim | Bar / Prong | Result / n | Verdict |\n")
        f.write("|---|---|---|---|\n")
        f.write(f"| **Claim (a) — Binary Accuracy** | Precision ≥ base+0.15, Recall ≥ 0.25, Gain ≥ 0.010 nats (p<0.05) | n={n_classified}, Gain={calib_gain:.4f} nats, p={cr1_test['p_value']:.4f} | **{claim_a_verdict}** |\n")
        f.write(f"| **Claim (b) — Lead Time** | Median ≥ 1 day, Share(≥1) ≥ 50% | n={n_lead_eval}, Median={median_lead}, Share(≥1)={share_lead_ge_1:.2%} | **{claim_b_verdict}** |\n")
        f.write(f"| **Claim (c) — Absorber Effect** | Δmin ≥ +2.0 (CI>0), Δpts > 0 (CI>0) | n={n_early_abs}, Δmin={early_min_ci['mean']:+.2f} [{early_min_ci['ci_lower']:+.2f}, {early_min_ci['ci_upper']:+.2f}], Δpts={early_pts_ci['mean']:+.2f} [{early_pts_ci['ci_lower']:+.2f}, {early_pts_ci['ci_upper']:+.2f}] | **{claim_c_verdict}** |\n")
        f.write(f"| Claim (b) — Market Move | Secondary OddsAccum window | Not attempted in this pass | UNMEASURABLE |\n")
        f.write(f"| Claim (c) — Price Capture | Secondary OddsAccum window | Not attempted in this pass | UNMEASURABLE |\n\n")

    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evaluate RES-13 grading harness")
    parser.add_argument("--frame-csv", default="frame_primary.csv", help="Primary frame CSV")
    parser.add_argument("--answers", default="answers.jsonl", help="Answers JSONL")
    parser.add_argument("--officials", default="officials.parquet", help="Officials Parquet")
    parser.add_argument("--boxscores", default="data/player_boxscores_master.csv", help="Boxscores CSV")
    parser.add_argument("--phase2", default="answers_items.jsonl", help="Phase 2 answers JSONL")
    parser.add_argument("--output-dir", default=".", help="Output directory")
    parser.add_argument("--et-dates", default="data/game_et_dates.csv", help="Path to game_et_dates.csv")
    args = parser.parse_args()

    run_grading(
        frame_csv=args.frame_csv,
        answers_jsonl=args.answers,
        officials_parquet=args.officials,
        boxscores_csv=args.boxscores,
        phase2_jsonl=args.phase2,
        output_dir=args.output_dir,
        et_dates_csv=args.et_dates,
    )
