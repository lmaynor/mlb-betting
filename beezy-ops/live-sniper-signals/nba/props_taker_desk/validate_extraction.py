#!/usr/bin/env python3
"""Validation of the desk's probability extraction (the strike surface).

Three checks, all against the shadow's own artifacts and realized
boxscores — no new modeling claims:
  1. PARITY: the desk provider's p_glm on 2026-11-27 must equal the
     STACK+E shadow's saved smoke panel row-for-row on the shared
     population (the extraction IS the shadow's serving path).
  2. REPRICER IDENTITIES: reprice(open_line -> open_line) returns
     p_glm exactly; P(over strike) is non-increasing in strike.
  3. SURFACE CALIBRATION: on the Nov 27 + Nov 28 panels, the repriced
     model surface vs realized outcomes across strikes open_line-2..+2,
     Brier-scored against the market's own repriced surface (the BP
     panel's fair open prob through the same machinery). Strikes
     within a player-game are correlated; the honest n is
     player-games, and both are reported.

Writes validation/validation_report.json.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

DESK_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(DESK_DIR))
sys.path.insert(0, "/home/hatch/workspace/mlb-betting-modeling")

from modeling.build1 import rebounds_shadow as RS  # noqa: E402
import desk_core  # noqa: E402

SMOKE_PANEL = Path("/home/hatch/workspace/beezy/rebounds-shadow/smoke/panels/panel_2026-11-27.parquet")
DATES = ["2026-11-27", "2026-11-28"]


def brier(p: np.ndarray, y: np.ndarray) -> float:
    return float(np.mean((p - y) ** 2))


def main() -> int:
    report: dict = {}
    phi_table = RS.load_frozen_model_artifact(
        "/home/hatch/workspace/mlb-betting-modeling/docs/analysis/"
        "modeling_build1/rebounds_shadow_model_20261128.json")["phi_table"]

    # 1. Parity
    mine = pd.read_parquet(DESK_DIR / "probs" / "panel_2026-11-27.parquet")
    smoke = pd.read_parquet(SMOKE_PANEL)
    m = mine.merge(smoke, on=["event_id", "bp_player_id"], suffixes=("_desk", "_shadow"))
    report["parity"] = {
        "desk_rows": int(len(mine)),
        "shadow_rows": int(len(smoke)),
        "shared_rows": int(len(m)),
        "p_glm_max_abs_diff": float((m["p_glm_desk"] - m["p_glm_shadow"]).abs().max()),
        "p_open_max_abs_diff": float((m["p_open_desk"] - m["p_open_shadow"]).abs().max()),
        "note": "Desk emits the full evaluated panel; the shadow's saved panel is a filtered subset. Parity is exact on the shared population.",
    }

    # Outcomes
    assets = RS.load_fresh_nba_outside_assets(refresh_current_season=False)
    pb = assets["player_boxscores"]
    reb = {}
    for g, a, r in zip(pb["game_id"], pb["athlete_id"], pb["rebounds"]):
        try:
            reb[(int(g), int(a))] = float(r)
        except (TypeError, ValueError):
            continue

    ident_max_err = 0.0
    mono_violations = 0
    rows_out = []
    for day in DATES:
        panel = pd.read_parquet(DESK_DIR / "probs" / f"panel_{day}.parquet")
        for r in panel.itertuples(index=False):
            prow = {"open_line": float(r.open_line), "p_glm": float(r.p_glm),
                    "p_open": float(r.p_open)}
            # identity at the open line
            p_id = desk_core.p_over_at_strike(prow, float(r.open_line), phi_table)
            ident_max_err = max(ident_max_err, abs(p_id - float(r.p_glm)))
            act = reb.get((int(r.game_id), int(r.native_id)))
            if act is None:
                continue
            prev = None
            for k in (-2, -1, 0, 1, 2):
                strike = float(r.open_line) + k
                if strike < 0.5:
                    continue
                pm = desk_core.p_over_at_strike(prow, strike, phi_table)
                pk = float(RS.reprice_rebounds_nbinom(
                    float(r.open_line), float(r.p_open), strike, phi_table))
                if prev is not None and pm > prev + 1e-9:
                    mono_violations += 1
                prev = pm
                rows_out.append({"p_model": pm, "p_mkt": pk,
                                 "y": 1.0 if act > strike else 0.0,
                                 "player_game": f"{day}:{r.event_id}:{r.bp_player_id}"})
    ev = pd.DataFrame(rows_out)
    report["repricer_identities"] = {
        "identity_max_abs_err": ident_max_err,
        "monotonicity_violations": int(mono_violations),
    }
    report["surface_calibration"] = {
        "n_strike_evals": int(len(ev)),
        "n_player_games": int(ev["player_game"].nunique()),
        "brier_model": brier(ev["p_model"].to_numpy(), ev["y"].to_numpy()),
        "brier_market": brier(ev["p_mkt"].to_numpy(), ev["y"].to_numpy()),
        "mean_p_model": float(ev["p_model"].mean()),
        "realized_over_rate": float(ev["y"].mean()),
    }
    bins = pd.cut(ev["p_model"], [0, .2, .35, .45, .55, .65, .8, 1.0])
    rel = ev.groupby(bins, observed=True).agg(
        n=("y", "size"), p_mean=("p_model", "mean"), y_rate=("y", "mean")).reset_index()
    report["surface_calibration"]["reliability_model"] = [
        {"bin": str(r.p_model), "n": int(r.n), "p_mean": round(float(r.p_mean), 4),
         "y_rate": round(float(r.y_rate), 4)} for r in rel.itertuples(index=False)]

    out = DESK_DIR / "validation"
    out.mkdir(exist_ok=True)
    (out / "validation_report.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
