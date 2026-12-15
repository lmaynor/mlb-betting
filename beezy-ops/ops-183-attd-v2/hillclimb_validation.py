"""MOD-45 Lane C hillclimb (Dec 11, 2026): band-wise recalibration iteration.

One measured change at a time, all under grading-protocol-1.0:
  STEP 1  Band-wise monotone recalibration fit on 2024 OOF rows only
          (band_recalibration.py), replacing the ITEM 5 single temperature.
          A two-parameter Platt fit on the same dev rows is reported as the
          comparator the task allowed as the alternative.
  STEP 2  Honest re-validation: recalibration + blend weight both fit on
          2024 only and frozen (provenance-checked), scored untouched on
          2025 with game-clustered paired intervals vs the market alone.
  STEP 3  Context shards of the frozen step-2 blend on untouched 2025:
          (a) one-sided price outliers — rows where the best single-book YES
              implied prob sits >= 5pp below the cross-book median (a genuine
              soft outlier quote exists in the banked per-book panel);
          (b) exchange-NO side — the NO contract (1 - p) on market
              favourites (panel_prob >= 0.50), the population where a NO
              position is the trade; no exchange flag exists in the banked
              panel, so this is a labelled proxy and the NO-side log loss is
              computed directly on NO outcomes;
          (c) SGP legs — no SGP menu data is banked; labelled proxy: the
              top-2 model-probability players per team-game, the canonical
              SGP leg pool.
          Shards go through gp.apply_shard_discipline as a confirmatory
          family of 3 with Holm step-down; anything failing the n>=100 /
          >=40 games / interval / Holm screens is a LEAD.
  STEP 4  Only if step 2's interval does not clear zero: ONE further change —
          the recalibration strength and the blend weight fit JOINTLY on
          2024 (grid over strength x weight minimising 2024 blend log loss),
          frozen, re-validated on untouched 2025 the same way. Then stop.

Outputs grade_outputs/hillclimb_results.json. Light re-scores only, run on
the rescued per-fold prediction parquets.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, Optional

import numpy as np
import pandas as pd

import grading_protocol as gp
from band_recalibration import (apply_platt, fit_band_recalibration_oof,
                                fit_platt)
from recalibration import apply_logit_scale, fit_recalibration_oof

HERE = Path(__file__).resolve().parent
CACHE = Path("/home/hatch/workspace/beezy/modeling-build1-cache")
COLS = ["game_id", "player_id", "team", "vacate_frac", "p_anytime", "panel_prob",
        "actual_anytime_td", "top2_teammate_out"]


def load_matched(name: str) -> pd.DataFrame:
    df = pd.read_parquet(HERE / "grade_outputs" / name, columns=COLS)
    m = df[(df["vacate_frac"] < 0.99) & df["panel_prob"].notna()].copy()
    m["row_key"] = m["game_id"].astype(str) + "|" + m["player_id"].astype(str)
    return m.reset_index(drop=True)


def ll(p, y) -> float:
    return float(gp.logloss(np.asarray(p, float), np.asarray(y, float)).mean())


def paired_gain(p_better, p_base, y, clusters, seed=42):
    diff = gp.logloss(np.asarray(p_base, float), np.asarray(y, float)) - gp.logloss(
        np.asarray(p_better, float), np.asarray(y, float))
    return gp.clustered_paired_interval(diff, np.asarray(clusters), reps=1000, seed=seed)


# ---------------------------------------------------------------------------
# Per-book dispersion for the outlier shard (same join rules as
# walkforward.build_bettingpros_consensus, extended with min/max implied).
# ---------------------------------------------------------------------------

BP_TEAM_MAP = {"JAC": "JAX", "LAR": "LA"}


def norm_name(s) -> str:
    if not isinstance(s, str):
        return ""
    s = s.lower().strip()
    s = re.sub(r"[.\'\\`-]", "", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", s)
    return re.sub(r"\s+", " ", s).strip()


def american_to_implied(odds: np.ndarray) -> np.ndarray:
    o = np.asarray(odds, dtype=np.float64)
    out = np.full(o.shape, np.nan)
    pos, neg = o > 0, o < 0
    out[pos] = 100.0 / (o[pos] + 100.0)
    out[neg] = (-o[neg]) / ((-o[neg]) + 100.0)
    return out


def build_book_dispersion(preds_2025: pd.DataFrame) -> pd.DataFrame:
    bp = pd.read_parquet(
        CACHE / "bp_nfl_props_touchdown-scored.parquet",
        columns=["date", "season_type", "away", "home", "event_id", "side", "line",
                 "book_id", "book_kind", "odds", "is_main"])
    bp = bp[(bp["season_type"] == "REG") & (bp["book_kind"] == "book")].copy()
    bp["away_nfl"] = bp["away"].replace(BP_TEAM_MAP)
    bp["home_nfl"] = bp["home"].replace(BP_TEAM_MAP)
    sched = pd.read_parquet(CACHE / "NFL" / "nflverse" / "schedules" / "schedules.parquet")
    sched_s = sched[(sched["season"] == 2025) & (sched["game_type"] == "REG")][
        ["game_id", "gameday", "away_team", "home_team"]].drop_duplicates("game_id")
    ev_map = (bp[["event_id", "date", "away_nfl", "home_nfl"]].drop_duplicates("event_id")
              .merge(sched_s, left_on=["date", "away_nfl", "home_nfl"],
                     right_on=["gameday", "away_team", "home_team"], how="inner"))
    bp = bp.merge(ev_map[["event_id", "game_id"]], on="event_id", how="inner")
    bp = bp[bp["game_id"].isin(set(preds_2025["game_id"]))].copy()
    bp["_is_main"] = bp["is_main"].fillna(False).astype(bool)
    has_main = bp.groupby(["event_id", "side"])["_is_main"].transform("any")
    bp = bp[(~has_main) | bp["_is_main"]]
    bp = bp[bp["line"].isin([0.5, 1.0])].copy()
    bp["implied_prob"] = american_to_implied(bp["odds"].to_numpy())
    bp_book = bp.groupby(["game_id", "event_id", "side", "book_id"], as_index=False)["implied_prob"].median()
    agg = (bp_book.groupby(["game_id", "event_id", "side"], as_index=False)
           .agg(best_prob=("implied_prob", "min"), worst_prob=("implied_prob", "max"),
                panel_check=("implied_prob", "median"), n_books_check=("book_id", "nunique")))
    agg["side_norm"] = agg["side"].map(norm_name)

    players = pd.read_parquet(CACHE / "NFL" / "nflverse" / "players" / "players.parquet")
    name_map: Dict[str, set] = {}
    for row in players.itertuples(index=False):
        keys = set()
        if isinstance(row.display_name, str):
            keys.add(norm_name(row.display_name))
        if isinstance(row.first_name, str) and isinstance(row.last_name, str):
            keys.add(norm_name(f"{row.first_name} {row.last_name}"))
        if isinstance(row.common_first_name, str) and isinstance(row.last_name, str):
            keys.add(norm_name(f"{row.common_first_name} {row.last_name}"))
        if isinstance(row.football_name, str) and isinstance(row.last_name, str):
            keys.add(norm_name(f"{row.football_name} {row.last_name}"))
        for k in keys:
            if k:
                name_map.setdefault(k, set()).add(str(row.gsis_id))
    game_players = preds_2025.groupby("game_id")["player_id"].apply(set).to_dict()
    rows = []
    for row in agg.itertuples(index=False):
        hits = [c for c in name_map.get(row.side_norm, set()) if c in game_players.get(row.game_id, set())]
        if len(hits) == 1:
            rows.append({"game_id": row.game_id, "player_id": hits[0],
                         "best_prob": float(row.best_prob), "worst_prob": float(row.worst_prob),
                         "panel_check": float(row.panel_check)})
    return pd.DataFrame(rows).drop_duplicates(["game_id", "player_id"])


def main() -> None:
    d24 = load_matched("preds_fold_A_2024.parquet")
    d25 = load_matched("preds_fold_B_2025.parquet")
    y24, pm24, pk24 = (d24[c].to_numpy(float) for c in ("actual_anytime_td", "p_anytime", "panel_prob"))
    y25, pm25, pk25 = (d25[c].to_numpy(float) for c in ("actual_anytime_td", "p_anytime", "panel_prob"))
    cl25 = d25["game_id"].to_numpy()
    out: Dict = {"protocol": gp.PROTOCOL_VERSION,
                 "lane": "MOD-45 Lane C hillclimb, Dec 11, 2026",
                 "n_2024_dev": int(len(d24)), "n_2025_holdout": int(len(d25)),
                 "n_games_2025": int(d25["game_id"].nunique())}

    # ---------------- STEP 1: band-wise recalibration on 2024 only ----------
    band = fit_band_recalibration_oof(pm24, y24, d24["row_key"], d25["row_key"])
    pm24_band = band.apply(pm24)
    pm25_band = band.apply(pm25)
    a_platt, b_platt = fit_platt(pm24, y24)
    pm24_platt = apply_platt(pm24, a_platt, b_platt)
    temp = fit_recalibration_oof(pm24, y24, d24["row_key"], d25["row_key"])
    pm24_temp = apply_logit_scale(pm24, temp.scale)
    gate_band = gp.dev_calibration_gate(pm24_band, y24)
    out["step1_band_recalibration"] = {
        "fit_fold": "2024 OOF rows only, frozen, provenance-checked vs 2025 keys",
        "band_table": band.table.as_dict(),
        "dev_logloss_2024": {"raw": ll(pm24, y24), "temperature_1.011": ll(pm24_temp, y24),
                             "platt_ab": ll(pm24_platt, y24), "bandwise": ll(pm24_band, y24)},
        "platt_params_fit_on_2024": {"intercept": a_platt, "slope": b_platt},
        "dev_gate_after_bandwise_devside": gate_band.as_dict(),
        "dev_gate_note": "Gate evaluated on the same 2024 rows the band map was fit on "
                         "(dev-side diagnostic, in-sample for the recalibration); the "
                         "binding honest test is the untouched 2025 score in step 2.",
        "slope_ece_2025_oos_bandwise": {"slope": gp.calibration_slope(pm25_band, y25),
                                        "ece": gp.ece(pm25_band, y25),
                                        "logloss": ll(pm25_band, y25)},
    }

    # ---------------- STEP 2: frozen blend, untouched 2025 ------------------
    w_rec = gp.fit_blend_weight_dev(pm24_band, pk24, y24, d24["row_key"])
    gp.check_blend_provenance(w_rec, d25["row_key"])
    w = w_rec.weight

    def blend25(pm, ww):
        return ww * pm + (1.0 - ww) * pk25

    arms = {
        "market_alone": pk25,
        "model_alone_bandwise": pm25_band,
        f"blend_bandwise_w{w:.2f}_devfit": blend25(pm25_band, w),
        "blend_bandwise_w0.28_frozen": blend25(pm25_band, 0.28),
    }
    step2 = {"blend_weight_fit_on_2024_bandwise": w,
             "holdout_2025_logloss": {k: ll(v, y25) for k, v in arms.items()},
             "holdout_2025_paired_gain_vs_market": {
                 k: paired_gain(v, pk25, y25, cl25) for k, v in arms.items() if k != "market_alone"}}
    headline_key = f"blend_bandwise_w{w:.2f}_devfit"
    headline = step2["holdout_2025_paired_gain_vs_market"][headline_key]
    step2["headline"] = {"arm": headline_key, "gain": headline["mean"],
                         "ci": [headline["lo"], headline["hi"]], "p_value": headline["p_value"],
                         "clears_zero": bool(headline["lo"] > 0)}
    out["step2_honest_revalidation"] = step2
    blend_frozen = arms[headline_key]

    # ---------------- STEP 3: context shards on untouched 2025 --------------
    disp = build_book_dispersion(d25)
    d25s = d25.merge(disp, on=["game_id", "player_id"], how="left")
    d25s["blend"] = blend_frozen
    d25s["outlier_gap"] = d25s["panel_prob"] - d25s["best_prob"]
    d25s["sgp_rank"] = d25s.groupby(["game_id", "team"])["p_anytime"].rank(
        method="first", ascending=False)

    shard_defs = [
        ("one_sided_price_outlier_best_yes_5pp_below_median",
         d25s["outlier_gap"] >= 0.05, "yes"),
        ("exchange_no_side_proxy_market_favourites_panel>=0.50",
         d25s["panel_prob"] >= 0.50, "no"),
        ("sgp_leg_proxy_top2_model_prob_per_team_game",
         d25s["sgp_rank"] <= 2, "yes"),
    ]
    shards = []
    for name, mask, side in shard_defs:
        sub = d25s[mask.fillna(False)].copy()
        if side == "no":
            pb, pmk, yy = 1.0 - sub["blend"].to_numpy(float), 1.0 - sub["panel_prob"].to_numpy(float), \
                1.0 - sub["actual_anytime_td"].to_numpy(float)
        else:
            pb, pmk, yy = sub["blend"].to_numpy(float), sub["panel_prob"].to_numpy(float), \
                sub["actual_anytime_td"].to_numpy(float)
        iv = paired_gain(pb, pmk, yy, sub["game_id"].to_numpy())
        shards.append({"name": name, "side": side, "n": int(len(sub)),
                       "n_games": int(sub["game_id"].nunique()),
                       "blend_logloss": ll(pb, yy), "market_logloss": ll(pmk, yy),
                       "interval": iv, "confirmatory": True})
    gp.apply_shard_discipline(shards)
    for s in shards:
        s["gain"] = s["interval"]["mean"]
        s["ci"] = [s["interval"]["lo"], s["interval"]["hi"]]
        s["p_value"] = s["interval"]["p_value"]
    out["step3_context_shards"] = {
        "family": "3 confirmatory shards, Holm step-down across survivors",
        "dispersion_join_coverage_2025": {
            "matched_rows_with_book_dispersion": int(d25s["best_prob"].notna().sum()),
            "of_n": int(len(d25s))},
        "shards": shards,
    }

    # ---------------- STEP 4: only if step 2 fails --------------------------
    if not step2["headline"]["clears_zero"]:
        grid_s = [0.0, 0.25, 0.5, 0.75, 1.0]
        grid_w = np.round(np.arange(0.0, 0.6001, 0.02), 4)
        best = None
        for s in grid_s:
            pm24_s = band.apply(pm24) if s == 1.0 else _apply_strength(band, pm24, s)
            for ww in grid_w:
                loss = ll(ww * pm24_s + (1.0 - ww) * pk24, y24)
                if best is None or loss < best[0]:
                    best = (loss, s, float(ww))
        _, s_star, w_star = best
        # Provenance: both parameters fit on 2024 rows only.
        rec4 = gp.BlendWeightRecord(weight=w_star, fit_source="dev_oof",
                                    fit_row_keys=tuple(d24["row_key"]), frozen=True)
        gp.check_blend_provenance(rec4, d25["row_key"])
        pm25_s = _apply_strength(band, pm25, s_star)
        blend4 = w_star * pm25_s + (1.0 - w_star) * pk25
        iv4 = paired_gain(blend4, pk25, y25, cl25)
        out["step4_joint_recal_blend_fit"] = {
            "change": "recalibration strength and blend weight fit JOINTLY on 2024 "
                      "(grid over strength {0,.25,.5,.75,1} x weight 0..0.60 by .02, "
                      "minimising 2024 blend log loss); frozen; provenance-checked",
            "fitted_strength": s_star, "fitted_weight": w_star,
            "dev_2024_blend_logloss": best[0],
            "holdout_2025_logloss": ll(blend4, y25),
            "holdout_2025_paired_gain_vs_market": iv4,
            "clears_zero": bool(iv4["lo"] > 0),
        }
    else:
        out["step4_joint_recal_blend_fit"] = {"ran": False,
                                              "reason": "step 2 cleared zero; step 4 not permitted"}

    path = HERE / "grade_outputs" / "hillclimb_results.json"
    path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))


def _apply_strength(band_record, p, s):
    from band_recalibration import BandRecalibrationRecord
    rec = BandRecalibrationRecord(table=band_record.table, strength=float(s),
                                  fit_row_keys=band_record.fit_row_keys)
    return rec.apply(p)


if __name__ == "__main__":
    main()
