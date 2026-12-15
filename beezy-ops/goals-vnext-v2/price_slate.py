"""OPS-92: price the Dec 7, 2026 slate for first / last goal.

Allocation parameters are fit on ALL games through Dec 6 (the production
fit; grading was the walk-forward in model.py). Lambdas for slate players
come from v1's final fit (slate_2026-12-07.csv, OPS-88); trailing
deployment features are the post-Dec-6 state, computed by appending a
dummy Dec 7 row per slate player to the trailing accumulation.
"""
import os

import numpy as np
import pandas as pd

import model as v2

HERE = os.path.dirname(os.path.abspath(__file__))
BEEZY = v2.BEEZY


def main():
    pg = pd.read_csv(os.path.join(BEEZY, "goals-vnext-v1-2026-12-07", "player_games.csv"))
    gg = pd.read_csv(os.path.join(BEEZY, "goals-vnext-v1-2026-12-07", "goalie_games.csv"))
    feats = pd.read_csv(os.path.join(BEEZY, "goals-vnext-v1-2026-12-07", "features.csv"))
    dep = pd.read_csv(os.path.join(HERE, "deployment.csv"))
    toi_state = pd.read_csv(os.path.join(BEEZY, "goals-vnext-v11-2026-12-07", "toi_state.csv"))
    events = pd.read_csv(os.path.join(HERE, "goal_events.csv"))
    games = pd.read_csv(os.path.join(HERE, "game_first_last.csv"))
    slate = pd.read_csv(os.path.join(BEEZY, "goals-vnext-v1-2026-12-07", "slate_2026-12-07.csv"))

    # final GLM (all data) for fitting allocation params on history
    train = feats[feats["gp_prior"] >= 3]
    beta = v2.v1.fit_poisson_glm(v2.v1.design(train), train["goals"].to_numpy(float))
    feats = feats.copy()
    feats["lam"] = np.exp(np.clip(v2.v1.design(feats) @ beta, -6, 1.5))

    # trailing features incl. dummy Dec 7 rows for slate players
    name2id = feats.drop_duplicates(["player_name", "team"]).set_index(
        ["player_name", "team"])["player_id"].to_dict()
    slate["player_id"] = [name2id.get((n, t)) for n, t in zip(slate["player_name"], slate["team"])]
    missing = slate["player_id"].isna().sum()
    if missing:
        print(f"WARNING: {missing} slate players unmatched to player_id")
    slate = slate.dropna(subset=["player_id"])
    slate["player_id"] = slate["player_id"].astype(int)
    dummy = pd.DataFrame({"player_id": slate["player_id"],
                          "game_id": 999999001, "game_date": "2026-12-07"})
    pgx = pd.concat([pg[["player_id", "game_id", "game_date"]], dummy], ignore_index=True)
    td = v2.trailing_deployment(pgx, dep, toi_state, events)
    td7 = td[td["game_id"] == 999999001].drop_duplicates("player_id").set_index("player_id")
    for c in ["p1_toi_tr", "start_rate_tr", "protect_frac_tr", "ot_frac_tr"]:
        slate[c] = [td7[c].get(pid, np.nan) for pid in slate["player_id"]]
    slate["protect_frac_tr"] = slate["protect_frac_tr"].fillna(1 / 18)
    slate["ot_frac_tr"] = slate["ot_frac_tr"].fillna(1 / 18)
    slate["p1_toi_tr"] = slate["p1_toi_tr"].fillna(240.0)
    slate["start_rate_tr"] = slate["start_rate_tr"].fillna(1 / 3)
    slate["lam"] = slate["lambda"]

    # fit allocation params on all games through Dec 6
    df = feats.merge(td[td["game_id"] != 999999001][
        ["player_id", "game_id", "p1_toi_tr", "start_rate_tr",
         "protect_frac_tr", "ot_frac_tr"]], on=["player_id", "game_id"], how="left")
    df["protect_frac_tr"] = df["protect_frac_tr"].fillna(1 / 18)
    df["ot_frac_tr"] = df["ot_frac_tr"].fillna(1 / 18)
    df["p1_toi_tr"] = df["p1_toi_tr"].fillna(240.0)
    df["start_rate_tr"] = df["start_rate_tr"].fillna(1 / 3)
    in_box = set(zip(pg["game_id"], pg["player_id"]))
    official = {}
    for gid, g in events.sort_values(["game_id", "sort_order"]).groupby("game_id"):
        ok = [r for _, r in g.iterrows() if (gid, r["scorer_id"]) in in_box]
        if ok:
            official[gid] = (ok[0]["scorer_id"], ok[-1]["scorer_id"])
    all_games = [(gid, g) for gid, g in df.groupby("game_id") if gid in official]
    first_scorer = {g: official[g][0] for g in official}
    last_scorer = {g: official[g][1] for g in official}
    a, b, _ = v2.fit_first(all_games, first_scorer)
    pi_en, pi_ot, _ = v2.fit_last(all_games, last_scorer)
    print(f"production fit on {len(all_games)} games: a={a:.2f} b={b:.2f} "
          f"pi_en={pi_en:.2f} pi_ot={pi_ot:.2f}")

    slate["game_key"] = [" vs ".join(sorted([t, o]))
                         for t, o in zip(slate["team"], slate["opponent"])]
    rows = []
    for game_key, g in slate.groupby("game_key"):
        team, opp = game_key.split(" vs ")[0], game_key.split(" vs ")[1]
        w = v2.first_weights(g, a, b)
        p_first = w / w.sum()
        R, E, O = v2.last_components(g)
        p_last = (1 - pi_en - pi_ot) * R + pi_en * E + pi_ot * O
        for i, (_, r) in enumerate(g.iterrows()):
            rows.append({"game": game_key, "player_id": int(r["player_id"]),
                         "player_name": r["player_name"], "team": r["team"], "opponent": r["opponent"],
                         "home": int(r["home"]), "lambda": float(r["lambda"]),
                         "p_first_goal": float(p_first[i]),
                         "p_last_goal": float(p_last[i]),
                         "p_first_rate_share": float(R[i]),
                         "protect_frac_tr": float(r["protect_frac_tr"]),
                         "start_rate_tr": float(r["start_rate_tr"])})
    out = pd.DataFrame(rows).sort_values(["game", "p_first_goal"], ascending=[True, False])
    path = os.path.join(HERE, "slate_2026-12-07_first_last.csv")
    out.to_csv(path, index=False)
    print(f"priced {len(out)} skaters in {out['game'].nunique()} games -> {path}")
    for game, g in out.groupby("game"):
        top_f = g.nlargest(3, "p_first_goal")
        top_l = g.nlargest(3, "p_last_goal")
        print(game, "| first:", ", ".join(f"{r.player_name} {r.p_first_goal:.1%}" for r in top_f.itertuples()),
              "| last:", ", ".join(f"{r.player_name} {r.p_last_goal:.1%}" for r in top_l.itertuples()))


if __name__ == "__main__":
    main()
