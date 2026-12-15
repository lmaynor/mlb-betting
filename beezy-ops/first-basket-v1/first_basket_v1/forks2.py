"""OPS-102 Step 1 (part 2): variant-coupling fork + Stage-3 feature ablation.

Dev window only (hoopR seasons 2022-2025). Monthly walk-forward folds; the
tip model and Stage 2 are fit ONCE per fold and cached across entrants, so
every entrant sees identical upstream predictions. Composed game-level log
loss is the metric throughout.
"""
import json

import numpy as np
import pandas as pd

import stages as S
from forks import (DEV_SEASONS, game_ll_rows, load, next_month, paired,
                   stage2_frame)

BASE = ["log_early_share", "log_first_share", "log_fg_pct", "log_ftr",
        "log_ft_pct", "log_fga36", "log_pts36", "is_top_ft", "log_tfb_fg"]
FAMILY_ADDS = {"stint": ["stint_rate"],
               "concession": ["log_conc", "paint_x"],
               "role": ["is_jumper", "is_spot"]}


def build_fold_cache(stage2_form):
    gf, pf, tips, games, heights = load()
    pf = S.add_top_ft(pf)
    gm = games.set_index("game_id")
    tfr = tips.copy()
    tfr["game_date"] = tfr.game_id.map(gm.game_date)
    tfr["season"] = tfr.game_id.map(gm.season)
    tfr["season_type"] = tfr.game_id.map(gm.season_type)
    tfr = tfr[tfr.season_type == 2]
    dev = gf[gf.season.isin(DEV_SEASONS)].sort_values("game_date")
    months = sorted(dev.game_date.str[:7].unique())
    cutoffs = [f"{m}-01" for m in months[1:]]
    cache = []
    for cut in cutoffs:
        train_g = dev[dev.game_date < cut]
        test_g = dev[(dev.game_date >= cut) & (dev.game_date < next_month(cut))]
        if test_g.empty or len(train_g) < 200:
            continue
        train_tips = tfr[(tfr.game_date < cut) & (tfr.game_date >= "2021-10-19")]
        tip_model = S.fit_tip(train_tips, heights, use_height=False)
        tip_model.use_h2h = True
        tip_preds = {}
        for g in pd.concat([train_g, test_g]).itertuples():
            tip_preds[g.game_id] = tip_model.predict(g.rule_home_jumper,
                                                     g.rule_away_jumper)
        s2tr = stage2_frame(train_g, tip_preds)
        s2te = stage2_frame(test_g, tip_preds)
        tm = S.TeamStageB().fit(s2tr) if stage2_form == "B" else S.TeamStageA().fit(s2tr)
        train_pf = pf[pf.game_id.isin(set(train_g.game_id))]
        test_pf = pf[pf.game_id.isin(set(test_g.game_id))]
        cache.append({"test_g": test_g, "train_pf": train_pf, "test_pf": test_pf,
                      "groups_tr": S.make_groups(train_pf),
                      "groups_te": S.make_groups(test_pf),
                      "pmap": {v: {r.game_id: float(p) for r, p in
                                   zip(s2te.itertuples(), tm.predict(s2te, v))}
                               for v in ("pt", "fg")}})
        print(f"fold {cut} cached", flush=True)
    return cache


def evaluate(cache, scorer_form, feats):
    rows = []
    for fold in cache:
        scorer = S.ScorerStage(scorer_form, feats).fit(fold["train_pf"],
                                                       fold["groups_tr"])
        for v in ("pt", "fg"):
            preds = scorer.predict_sets(fold["test_pf"], v, fold["groups_te"])
            for r in game_ll_rows(fold["test_g"], fold["pmap"][v], preds, v):
                r["variant"] = v
                rows.append(r)
    return rows


def main():
    import sys
    stage2_form = sys.argv[1] if len(sys.argv) > 1 else "B"
    cache = build_fold_cache(stage2_form)
    results = {}

    variant_rows = {}
    for form in ("separate", "stacked", "anchored"):
        variant_rows[form] = evaluate(cache, form, BASE)
        results[f"variant_{form}"] = float(np.mean([r["ll"] for r in variant_rows[form]]))
        print(f"VARIANT {form}: LL {results[f'variant_{form}']:.4f} "
              f"n={len(variant_rows[form])}", flush=True)
    for other in ("separate", "stacked"):
        ci, la, lb = paired(variant_rows[other], variant_rows["anchored"])
        results[f"variant_{other}_vs_anchored"] = ci
    ci, la, lb = paired(variant_rows["separate"], variant_rows["stacked"])
    results["variant_separate_vs_stacked"] = ci
    winner = min(("separate", "stacked", "anchored"),
                 key=lambda f: results[f"variant_{f}"])
    results["variant_winner"] = winner
    json.dump(results, open("data/fork2_results.json", "w"), indent=1)
    print("VARIANT WINNER:", winner, flush=True)

    abl = {"base": BASE,
           "base_minus_direct": [f for f in BASE if not f.startswith("log_tfb")],
           "base_plus_stint": BASE + FAMILY_ADDS["stint"],
           "base_plus_concession": BASE + FAMILY_ADDS["concession"],
           "base_plus_role": BASE + FAMILY_ADDS["role"],
           "full_thick": BASE + FAMILY_ADDS["stint"] + FAMILY_ADDS["concession"]
           + FAMILY_ADDS["role"]}
    abl_rows = {}
    for name, feats in abl.items():
        if name == "base":
            abl_rows[name] = variant_rows[winner]
        else:
            abl_rows[name] = evaluate(cache, winner, feats)
        results[f"abl_{name}"] = float(np.mean([r["ll"] for r in abl_rows[name]]))
        print(f"ABL {name}: LL {results[f'abl_{name}']:.4f} n={len(abl_rows[name])}",
              flush=True)
        if name != "base":
            ci, la, lb = paired(abl_rows[name], abl_rows["base"])
            results[f"abl_{name}_vs_base"] = ci
        json.dump(results, open("data/fork2_results.json", "w"), indent=1)
    print(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
