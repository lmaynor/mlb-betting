"""OPS-102 bottom_up_v1: production composer.

fit_model() trains the three stages on a date window with the locked spec;
predict_game() composes one game's two variant distributions from emitted
feature rows. The artifact is a plain dict (picklable) carrying the fitted
stages, the spec, the config hash, and the trained-through date.
"""
import hashlib
import json

import numpy as np
import pandas as pd

from . import stages as S


def config_hash(spec):
    return hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()[:16]


def load_spec(config_dir):
    """The locked spec: model_spec_v1.yaml is the document of record;
    model_spec_v1.json is its machine copy (stdlib json, no yaml dependency)."""
    with open(f"{config_dir}/model_spec_v1.json") as fh:
        return json.load(fh)


def stage2_frame(gf, tip_preds):
    df = gf.copy()
    df["p_tip"] = [tip_preds.get(gid, 0.5) for gid in df.game_id]
    df["p_tip"] = df.p_tip.clip(1e-4, 1 - 1e-4)
    import numpy as _np
    df["tip_logit"] = _np.log(df.p_tip / (1 - df.p_tip))
    df["s_h_pt"], df["s_a_pt"] = df.home_s_pt, df.away_s_pt
    df["s_h_fg"], df["s_a_fg"] = df.home_s_fg, df.away_s_fg
    df["open_diff"] = df.home_first_poss_pt - df.away_first_poss_pt
    df["eff_ts_diff"] = df.home_eff_ts - df.away_eff_ts
    df["eff_tov_diff"] = df.home_eff_tov - df.away_eff_tov
    df["ftr_diff"] = df.home_team_ftr - df.away_team_ftr
    df["team_first_pt"] = df.label_team_first_pt
    df["team_first_fg"] = df.label_team_first_fg
    return df


def fit_model(gf, pf, tips, games, heights, spec, train_start, train_end):
    """All training rows have train_start <= game_date < train_end. The caller
    enforces the firewall (burn-in seasons are never in the window)."""
    gm = games.set_index("game_id")
    tfr = tips.copy()
    tfr["game_date"] = tfr.game_id.map(gm.game_date)
    tfr["season"] = tfr.game_id.map(gm.season)
    tfr["season_type"] = tfr.game_id.map(gm.season_type)
    tfr = tfr[tfr.season_type == 2]
    train_tips = tfr[(tfr.game_date >= train_start) & (tfr.game_date < train_end)]
    tip_model = S.fit_tip(train_tips, heights,
                          use_height=bool(spec["tip"].get("height_cold_start", False)))
    tip_model.use_h2h = bool(spec["tip"].get("h2h_residual", True))

    train_g = gf[(gf.game_date >= train_start) & (gf.game_date < train_end)]
    tip_preds = {g.game_id: tip_model.predict(g.rule_home_jumper, g.rule_away_jumper)
                 for g in train_g.itertuples()}
    s2 = stage2_frame(train_g, tip_preds)
    if spec["stage2"]["form"] == "B":
        team_model = S.TeamStageB().fit(s2)
    else:
        team_model = S.TeamStageA().fit(s2)
    train_pf = pf[pf.game_id.isin(set(train_g.game_id))]
    train_pf = S.add_top_ft(train_pf)
    scorer = S.ScorerStage(spec["stage3"]["variant_form"], spec["stage3"]["features"],
                           l2=spec["stage3"].get("l2", 1.0),
                           lam_shared=spec["stage3"].get("lam_shared", 50.0),
                           lam_ft=spec["stage3"].get("lam_ft", 5.0)).fit(train_pf)
    return {"spec": spec, "config_hash": config_hash(spec),
            "trained_through": train_end, "tip_model": tip_model,
            "team_model": team_model, "scorer": scorer,
            "stage2_form": spec["stage2"]["form"]}


def predict_game(artifact, grow, prows):
    """grow: one game-feature row (dict); prows: player-feature rows (list of
    dicts) for the proposed lineups (12 rows: 5+bench per team).
    Returns {variant: {player_key|'bench_other:<TEAM>': prob}, diagnostics}."""
    tip_model = artifact["tip_model"]
    p_tip = tip_model.predict(grow["rule_home_jumper"], grow["rule_away_jumper"])
    gdf = stage2_frame(pd.DataFrame([grow]), {grow["game_id"]: p_tip})
    pf = S.add_top_ft(pd.DataFrame(prows))
    out = {}
    diag = {"jumpers": {"home": grow["rule_home_jumper"],
                        "away": grow["rule_away_jumper"]},
            "p_tip_home": float(p_tip), "p_team_home": {}}
    for v in ("pt", "fg"):
        p_home = float(artifact["team_model"].predict(gdf, v)[0])
        diag["p_team_home"][v] = p_home
        preds = artifact["scorer"].predict_sets(pf, v)
        dist = {}
        for team, side_p in ((grow["home_team"], p_home),
                             (grow["away_team"], 1 - p_home)):
            players, q = preds.get((grow["game_id"], team), (None, None))
            if players is None:
                continue
            for pl, pq in zip(players, q):
                if pl == "bench_other":
                    dist[f"bench_other:{team}"] = side_p * float(pq)
                else:
                    dist[pl] = side_p * float(pq)
        out[v] = dist
    return out, diag


def project_onto_listed(dist, listed_keys, team_of_key, floor=1e-4):
    """Project a model distribution onto a book's listed set (DEC-09 arm
    treatment): listed starters keep their mass; listed non-starters split
    their team's bench_other mass equally; floor, then renormalize."""
    probs = {}
    bench_listed = {}
    for k in listed_keys:
        if k in dist:
            probs[k] = dist[k]
    for k in listed_keys:
        if k not in probs:
            bench_listed.setdefault(team_of_key.get(k), []).append(k)
    for t, ks in bench_listed.items():
        mass = dist.get(f"bench_other:{t}", 0.0)
        if ks and mass > 0:
            for k in ks:
                probs[k] = mass / len(ks)
    for k in listed_keys:
        probs[k] = max(probs.get(k, 0.0), floor)
    z = sum(probs.values())
    return {k: v / z for k, v in probs.items()}
