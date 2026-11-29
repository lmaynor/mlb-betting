"""Stage 1 retest, step 3: price every clean-era panel row with BOTH stacks.

Hierarchical stack: engine_eval.replay_hierarchical in market mode (line = the panel's open_line,
target = the closing consensus at that same line), market-free stripped env, live=None,
use_weather=False -- the configuration the verification gate asserted. P_fund = the replay's
two-way-normalised P(over open_line) (p_hier column).

ML stack: nfl.models.props.train_stat per (stat, test season), trained ONLY on earlier seasons
(the repo benchmark's own walk-forward protocol), on the PURGED feature frame with the PBP-context
pace block enabled (include_pbp_ctx=True). Test rows are the panel rows joined to the feature
frame on (gsis_id, game_id) with the stack's own eligibility flag = 1. P_fund = two-way-normalised
P(over open_line) from predict_prob. A --ml-no-inj variant additionally drops the injury columns
(sensitivity for the game-week-report timing caveat).

Population: panel rows from the clean era (2022-2024) with a closing consensus at the open line
(p_close_at_open present, any book count; the >= 2-book primary cut is applied at scoring).
Every exclusion is counted in pricing_counts.json.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from nfl.features.props_features import feature_columns
from nfl.models import props as P
from nfl.props import engine_eval as EE
from nfl.props import env_adjust as EA
from nfl.stage1 import purge

ERA = (2022, 2023, 2024)
HIER_STATS = ("rec_yds", "rush_yds", "pass_tds")
ML_STATS = {"rec_yds": "rec_yds", "receptions": "receptions", "rush_yds": "rush_yds",
            "pass_tds": "pass_tds", "pass_yds": "pass_yds", "pass_attempts": "pass_attempts",
            "pass_completions": "completions", "rush_attempts": "rush_attempts"}
KEEP = ["stat", "season", "week", "game_id", "gsis_id", "event_id", "open_line", "p_open",
        "p_close_at_open", "n_close_at_open", "close_disp_at_open", "is_same_line", "open_upd_utc"]


def load_panel(data: Path, stat: str) -> pd.DataFrame:
    p = pd.read_parquet(data / f"panel_{stat}.parquet")
    p = p[p["season"].isin(ERA) & p["p_close_at_open"].notna()].copy()
    p = p.sort_values("n_close_at_open", ascending=False).drop_duplicates(["gsis_id", "game_id"], keep="first")
    return p


def price_hierarchical(data: Path, counts: dict) -> None:
    from nfl.data.read import load
    env_tbl = purge.strip_env(EA.game_env_table(load("schedules")))
    gd_map = dict(zip(env_tbl["game_id"], env_tbl["gameday"].astype(str).str[:10]))
    logs = EE.load_player_logs(range(2021, 2025))
    for stat in HIER_STATS:
        panel = load_panel(data, stat)
        market = {}
        for r in panel.itertuples():
            gd = gd_map.get(r.game_id)
            if gd is not None:
                market[(r.gsis_id, gd, stat)] = {"line": float(r.open_line),
                                                 "p_market": float(r.p_close_at_open),
                                                 "n_books": int(r.n_close_at_open)}
        res = EE.replay_hierarchical(logs, list(ERA), env_tbl, stats=[stat], live=None, market=market)
        priced = res[["player_id", "game_id", "stat", "p_hier"]].rename(
            columns={"player_id": "gsis_id", "p_hier": "p_fund"})
        out = panel.merge(priced, on=["gsis_id", "game_id", "stat"], how="left")
        counts[f"hier_{stat}"] = {"panel_rows": int(len(panel)),
                                  "priced": int(out["p_fund"].notna().sum()),
                                  "unpriced_no_replay_row": int(out["p_fund"].isna().sum())}
        out[KEEP + ["p_fund"]].to_parquet(data / f"priced_hier_{stat}.parquet", index=False)
        print(f"[price] hier {stat}: {counts[f'hier_{stat}']}", flush=True)


def price_ml(data: Path, counts: dict, no_inj: bool = False) -> None:
    feats = pd.read_parquet(data / "ml_features_2020_2024.parquet")
    feats = purge.purge_frame(feats)
    purge.assert_market_free(feature_columns(feats, include_pbp_ctx=True), "ml pricing frame")
    if no_inj:
        inj = [c for c in feats.columns if "inj" in c or "missing" in c]
        feats = feats.drop(columns=inj)
        counts["ml_no_inj_dropped_columns"] = inj
    tag = "ml_noinj" if no_inj else "ml"
    for stat, spec_key in ML_STATS.items():
        panel = load_panel(data, stat)
        spec = P.SPECS[spec_key]
        parts = []
        cnt = {"panel_rows": int(len(panel)), "priced": 0, "dropped_not_eligible_or_no_feature_row": 0}
        for season in ERA:
            train = feats[feats["season"] < season]
            model = P.train_stat(train, spec_key, include_pbp_ctx=True)
            test = feats[(feats["season"] == season) & (feats[spec.elig] == 1)]
            test = test[["player_id", "game_id"] + [c for c in model.features if c in test.columns]]
            m = panel[panel["season"] == season].merge(
                test, left_on=["gsis_id", "game_id"], right_on=["player_id", "game_id"], how="inner")
            cnt["dropped_not_eligible_or_no_feature_row"] += int((panel["season"] == season).sum() - len(m))
            if m.empty:
                continue
            pr = P.predict_prob(model, m, m["open_line"].to_numpy())
            denom = pr["p_over"].to_numpy() + pr["p_under"].to_numpy()
            m = m.assign(p_fund=np.where(denom > 0, pr["p_over"].to_numpy() / np.maximum(denom, 1e-12), np.nan))
            parts.append(m[KEEP + ["p_fund"]])
            cnt["priced"] += int(m["p_fund"].notna().sum())
        out = pd.concat(parts, ignore_index=True) if parts else panel.iloc[0:0].assign(p_fund=pd.Series(dtype=float))
        out.to_parquet(data / f"priced_{tag}_{stat}.parquet", index=False)
        counts[f"{tag}_{stat}"] = cnt
        print(f"[price] {tag} {stat}: {cnt}", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(Path.home() / "workspace/beezy/stage1-retest-data"))
    ap.add_argument("--stacks", default="hier,ml")
    ap.add_argument("--ml-no-inj", action="store_true")
    a = ap.parse_args()
    data = Path(a.data)
    counts: dict = {}
    if "hier" in a.stacks:
        price_hierarchical(data, counts)
    if "ml" in a.stacks:
        price_ml(data, counts, no_inj=a.ml_no_inj)
    prev = {}
    cj = data / "pricing_counts.json"
    if cj.exists():
        prev = json.loads(cj.read_text())
    prev.update(counts)
    cj.write_text(json.dumps(prev, indent=1, default=str))
    print(f"[price] counts -> {cj}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
