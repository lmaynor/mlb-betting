"""Validation for ast3pm_scorer.py.

Proves, against the banked artifacts themselves, that the forward
scorer is the same machinery the Dec 2 refits graded:

1. Core math: recomputing p_raw_new / p_hinge_new for the refit's
   joined holdout rows from their saved inputs (priors snapshot,
   T2 components, line) with the fitted constants reproduces
   holdout_graded.parquet.
2. Priors update: snapshot -> stage-1 gap + update -> next snapshot,
   chained on consecutive archive games, matches the engine's own
   snapshots (ast, fgm3, minutes states).
3. T1: the reimplemented walk-forward + second stage reproduces
   t1_game_priors.parquet (weights, points, sigma head) and the
   t1_metrics.json constants.
4. T2: rebuilding archive games' components from snapshots + T1 +
   fitres with the forward code path reproduces
   t2_minutes_mixture.parquet.
5. Possession formula: the box formula used for the 2026-27 T1 roll,
   measured against the archive's stint-summed possessions on
   2025-26 games.

Run: ~/workspace/.minutes-venv/bin/python validate_ast3pm_scorer.py
Prints one PASS/FAIL line per check with the max abs diff.
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

import ast3pm_scorer as S

BASE = S.BASE
results = {}


def check(name: str, ok: bool, detail: str) -> None:
    results[name] = {"pass": bool(ok), "detail": detail}
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")


# ------------------------------------------------------------ 1. core
def check_core_math() -> None:
    fitted = json.loads((S.REFIT / "fitted_params.json").read_text())
    metrics = json.loads((S.REFIT / "metrics.json").read_text())
    joined = pd.read_parquet(S.REFIT / "joined_priced_rows.parquet")
    graded = pd.read_parquet(S.REFIT / "holdout_graded.parquet")
    joined["game_date"] = pd.to_datetime(joined["game_date"])
    graded["game_date"] = pd.to_datetime(graded["game_date"])
    joined = joined.rename(columns={"stat": "family"})
    m = graded.merge(
        joined,
        on=["family", "game_date", "event_id", "player", "line"],
        how="left", suffixes=("", "_j"))
    have = m["ast36_mu"].notna()
    m = m[have]
    worst_raw = 0.0
    worst_hinge = 0.0
    for fam, market in (("MOD-AST-v2", "assists"), ("MOD-3PM-v2", "threes")):
        sub = m[m["family"] == market]
        if not len(sub):
            check(f"core_math_{market}", False, "no joined holdout rows")
            continue
        rate_col = "ast36_mu" if market == "assists" else "fgm336_mu"
        var_col = "ast36_var" if market == "assists" else "fgm336_var"
        r_pop = float(metrics[market]["r_pop"])
        s_hat = float(metrics[market]["s_hat"])
        alpha = S.ALPHA_BASE[market]
        rate_used = r_pop + s_hat * (sub[rate_col].values - r_pop)
        ae = S.alpha_eff_of(alpha, rate_used, sub[var_col].values, s_hat)
        comps = [(sub["w_competitive"].values, sub["mu_comp"].values,
                  sub["sd_comp"].values),
                 (sub["w_blowout"].values, sub["mu_blow"].values,
                  sub["sd_blow"].values),
                 (sub["w_ot"].values, sub["mu_ot"].values, sub["sd_ot"].values)]
        p_raw = S.p_over_mixture(rate_used, comps, ae, sub["line"].values)
        h = fitted[fam]["hinge"]
        p_hinge = S.hinge_apply(p_raw, h["a"], h["b"], h["c"])
        d_raw = float(np.max(np.abs(p_raw - sub["p_raw_new"].values)))
        d_hinge = float(np.max(np.abs(p_hinge - sub["p_hinge_new"].values)))
        worst_raw = max(worst_raw, d_raw)
        worst_hinge = max(worst_hinge, d_hinge)
        check(f"core_math_{market}", d_raw < 1e-9 and d_hinge < 1e-9,
              f"n={len(sub)} max|dp_raw|={d_raw:.2e} max|dp_hinge|={d_hinge:.2e}")


# ------------------------------------------------------- 2. priors roll
def check_priors_chain() -> None:
    consts = S.stage1_constants()
    final = pd.read_parquet(S.ENG_TABLES / "priors_v2_final.parquet")
    roll = S.PriorsRoll(consts, final, bridge={})
    snap = pd.read_parquet(S.ENG_TABLES / "priors_v2_snapshots.parquet")
    pg = pd.read_parquet(
        S.DUCK02 / "player_game_repaired.parquet",
        columns=["game_id", "person_id", "ast", "ast_official", "fgm3",
                 "minutes", "minutes_official"])
    pg["ast"] = pg["ast_official"].fillna(pg["ast"])
    pg["exposure"] = pg["minutes_official"].fillna(pg["minutes"])
    obs = pg.set_index(["game_id", "person_id"])
    snap = snap.sort_values(["person_id", "game_date", "game_id"])
    rng = np.random.default_rng(20261202)
    players = rng.choice(snap["person_id"].unique(), size=60, replace=False)
    worst = 0.0
    n_pairs = 0
    for pid in players:
        rows = snap[snap["person_id"] == pid]
        seq = list(rows.itertuples(index=False))
        for cur, nxt in zip(seq, seq[1:]):
            st = {"ast_mu": cur.ast36_mu, "ast_var": cur.ast36_var,
                  "fgm3_mu": cur.fgm336_mu, "fgm3_var": cur.fgm336_var,
                  "min_mu": cur.min_mu, "min_var": cur.min_var,
                  "n": int(cur.n_prior_games),
                  "last_date": (pd.Timestamp(cur.last_update_date)
                                if pd.notna(cur.last_update_date) else None)}
            o = obs.loc[(cur.game_id, pid)]
            roll._update(st, float(o["exposure"]), float(o["ast"]),
                         float(o["fgm3"]), pd.Timestamp(cur.game_date))
            roll._apply_gap(st, pd.Timestamp(nxt.game_date))
            for mine, theirs in (
                    (st["ast_mu"], nxt.ast36_mu), (st["ast_var"], nxt.ast36_var),
                    (st["fgm3_mu"], nxt.fgm336_mu),
                    (st["fgm3_var"], nxt.fgm336_var),
                    (st["min_mu"], nxt.min_mu), (st["min_var"], nxt.min_var)):
                worst = max(worst, abs(float(mine) - float(theirs)))
            n_pairs += 1
    check("priors_chain", worst < 1e-9,
          f"{n_pairs} consecutive-game chains over 60 players, "
          f"max state diff {worst:.2e}")


# ------------------------------------------------------------- 3. T1
def check_t1() -> None:
    t1_metrics = json.loads((S.ENG_OUTPUTS / "t1_metrics.json").read_text())
    t1, full = S.run_t1_archive(float(t1_metrics["chosen_halflife"]))
    d_hca = abs(t1.second["hca"] - t1_metrics["hca"])
    d_sig = abs(t1.second["sigma_global"] - t1_metrics["sigma_global"])
    check("t1_constants", d_hca < 1e-9 and d_sig < 1e-9,
          f"|dhca|={d_hca:.2e} |dsigma_global|={d_sig:.2e}")
    ref = pd.read_parquet(S.ENG_TABLES / "t1_game_priors.parquet")
    mine = full.copy()
    home = mine.rename(columns={"pts_h": "pts_pred"})[
        ["game_id", "home_id", "w_competitive", "w_blowout", "w_ot",
         "ot_regime_total", "sigma_head", "p_ot", "p_blowout", "pts_pred"]]
    home["team_id"] = home["home_id"]
    home["margin_mean"] = mine["margin_mean"]
    away = mine.rename(columns={"pts_a": "pts_pred"})[
        ["game_id", "away_id", "w_competitive", "w_blowout", "w_ot",
         "ot_regime_total", "sigma_head", "p_ot", "p_blowout", "pts_pred"]]
    away["team_id"] = away["away_id"]
    away["margin_mean"] = -mine["margin_mean"]
    both = pd.concat([home.drop(columns=["home_id"]),
                      away.drop(columns=["away_id"])], ignore_index=True)
    m = ref.merge(both, on=["game_id", "team_id"], how="inner",
                  suffixes=("_ref", "_mine"))
    worst = 0.0
    for col in ("w_competitive", "w_blowout", "w_ot", "ot_regime_total",
                "sigma_head", "p_ot", "p_blowout", "pts_pred", "margin_mean"):
        worst = max(worst, float(np.max(np.abs(
            m[f"{col}_mine"] - m[f"{col}_ref"]))))
    check("t1_table", worst < 1e-8,
          f"{len(m)} team-game rows, max abs diff {worst:.2e}")


# ------------------------------------------------------------- 4. T2
def check_t2() -> None:
    t2_metrics = json.loads((S.ENG_OUTPUTS / "t2_metrics.json").read_text())
    fitres = t2_metrics["fit"]
    pooled_sd = S.t2_pooled_sd()
    snap = pd.read_parquet(S.ENG_TABLES / "priors_v2_snapshots.parquet",
                           columns=["game_id", "person_id", "min_mu"])
    t1tab = pd.read_parquet(S.ENG_TABLES / "t1_game_priors.parquet",
                            columns=["game_id", "team_id", "w_competitive",
                                     "w_blowout", "w_ot", "ot_regime_total"])
    t2tab = pd.read_parquet(S.ENG_TABLES / "t2_minutes_mixture.parquet")
    pg = pd.read_parquet(
        S.DUCK02 / "player_game_repaired.parquet",
        columns=["game_id", "person_id", "team_id", "started"])
    tg = pd.read_parquet(S.ENG_TABLES / "team_game.parquet",
                         columns=["game_id", "game_date"])
    dmap = tg.drop_duplicates("game_id").set_index("game_id")["game_date"]
    pg["game_date"] = pd.to_datetime(pg["game_id"].map(dmap))
    pg = pg.sort_values(["person_id", "game_date", "game_id"]).reset_index(drop=True)
    ewm = (pg.groupby("person_id")["started"]
           .transform(lambda s: s.astype(float).ewm(halflife=8).mean()))
    pg["started_ewm_pre"] = ewm.groupby(pg["person_id"]).shift(1)
    pg = pg.merge(snap, on=["game_id", "person_id"], how="inner")
    rng = np.random.default_rng(20261202)
    games = rng.choice(t2tab["game_id"].unique(), size=40, replace=False)
    worst = 0.0
    n_rows = 0
    ref = t2tab.set_index(["game_id", "person_id"])
    t1w = t1tab.set_index(["game_id", "team_id"])
    for gid in games:
        sub = pg[pg["game_id"] == gid]
        for tid, team in sub.groupby("team_id"):
            w = t1w.loc[(gid, tid)]
            roster = []
            for r in team.itertuples(index=False):
                pre = r.started_ewm_pre
                role = (pre >= 0.5) if pd.notna(pre) else (r.min_mu >= 22.0)
                roster.append({"key": int(r.person_id),
                               "min_mu": float(r.min_mu),
                               "role_starter": bool(role)})
            built = S.t2_components(
                roster, fitres,
                {"w_competitive": float(w["w_competitive"]),
                 "w_blowout": float(w["w_blowout"]),
                 "w_ot": float(w["w_ot"]),
                 "ot_regime_total": float(w["ot_regime_total"])},
                pooled_sd)
            for b in built:
                rr = ref.loc[(gid, b["key"])]
                for col in ("mu_comp", "sd_comp", "mu_blow", "sd_blow",
                            "mu_ot", "sd_ot"):
                    worst = max(worst, abs(float(b[col]) - float(rr[col])))
                n_rows += 1
    check("t2_reconstruction", worst < 1e-8,
          f"{n_rows} player rows over 40 games, max abs diff {worst:.2e}")


# ------------------------------------------------- 5. possession formula
def check_poss() -> None:
    pg = pd.read_parquet(
        S.DUCK02 / "player_game_repaired.parquet",
        columns=["game_id", "team_id", "season", "fga", "fta", "oreb", "tov"])
    pg = pg[pg["season"] == "2025-26"]
    est = pg.groupby(["game_id", "team_id"]).apply(
        lambda d: d["fga"].sum() + 0.44 * d["fta"].sum()
        - d["oreb"].sum() + d["tov"].sum(), include_groups=False)
    tg = pd.read_parquet(S.ENG_TABLES / "team_game.parquet",
                         columns=["game_id", "team_id", "season", "poss"])
    tg = tg[tg["season"] == "2025-26"].set_index(["game_id", "team_id"])
    j = pd.DataFrame({"est": est}).join(tg[["poss"]], how="inner")
    rel = float(np.mean(np.abs(j["est"] - j["poss"]) / j["poss"]))
    check("possession_formula", rel < 0.03,
          f"{len(j)} team-games, mean |formula - stint| / stint = {rel:.4f}")


# --------------------------------------- 6. forward roster rule effect
def check_roster_rule() -> None:
    """On sampled 2025-26 games, rebuild each team's components the
    forward way (core = played in the team's most recent box game;
    states from snapshots) and measure how far the played players'
    mixture-mean minutes move versus the archive's realized-roster
    components. This prices the one place the forward scorer cannot
    match the archive's information: it does not know tonight's
    dressed roster. Wider core unions measured worse (last-3 union:
    3.54 minutes); production additionally applies the injury bank's
    Out/Doubtful exclusions, which this in-archive check cannot."""
    t2_metrics = json.loads((S.ENG_OUTPUTS / "t2_metrics.json").read_text())
    fitres = t2_metrics["fit"]
    pooled_sd = S.t2_pooled_sd()
    box = S.load_box_season(2025)
    snap = pd.read_parquet(S.ENG_TABLES / "priors_v2_snapshots.parquet",
                           columns=["game_id", "person_id", "game_date",
                                    "min_mu", "player_name"])
    pid2surname = (snap.drop_duplicates("person_id")
                   .set_index("person_id")["player_name"]
                   .map(S.surname).to_dict())
    snap["game_date"] = pd.to_datetime(snap["game_date"])
    t1tab = pd.read_parquet(S.ENG_TABLES / "t1_game_priors.parquet",
                            columns=["game_id", "team_id", "w_competitive",
                                     "w_blowout", "w_ot", "ot_regime_total"])
    t2tab = pd.read_parquet(S.ENG_TABLES / "t2_minutes_mixture.parquet")
    pg = pd.read_parquet(
        S.DUCK02 / "player_game_repaired.parquet",
        columns=["game_id", "person_id", "team_id", "started"])
    tg = pd.read_parquet(S.ENG_TABLES / "team_game.parquet",
                         columns=["game_id", "game_date"])
    dmap = tg.drop_duplicates("game_id").set_index("game_id")["game_date"]
    pg["game_date"] = pd.to_datetime(pg["game_id"].map(dmap))
    pg = pg.sort_values(["person_id", "game_date", "game_id"]).reset_index(drop=True)
    ewm = (pg.groupby("person_id")["started"]
           .transform(lambda s: s.astype(float).ewm(halflife=8).mean()))
    pg["started_ewm_pre"] = ewm.groupby(pg["person_id"]).shift(1)
    # box game_id (box master) and duck02 game_id are different id
    # spaces; bridge games by (date, team set) through team_game dates:
    # the box master date for a game equals the archive date here.
    box["surname"] = box["name"].map(S.surname)
    # per (team_abbr, date): core from last 3 team dates before the date
    team_dates = {a: sorted(set(d)) for a, d in
                  box.groupby("team_abbr")["date"].apply(list).items()}
    rng = np.random.default_rng(20261202)
    cand_games = t2tab[t2tab["season"] == "2025-26"]["game_id"].unique()
    games = rng.choice(cand_games, size=10, replace=False)
    t2idx = t2tab.set_index(["game_id", "person_id"])
    t1idx = t1tab.set_index(["game_id", "team_id"])
    snap_by_person = {pid: g.sort_values("game_date")
                      for pid, g in snap.groupby("person_id")}
    pg_by_person = {pid: g.sort_values("game_date")
                    for pid, g in pg.groupby("person_id")}
    diffs = []
    for gid in games:
        rows = t2tab[t2tab["game_id"] == gid]
        gdate = pd.Timestamp(rows["game_date"].iloc[0])
        for tid, team in rows.groupby("team_id"):
            abbr = S.TEAM_ABBR[tid]
            dates = [d for d in team_dates.get(abbr, []) if d < str(gdate.date())]
            last1 = dates[-1:]
            core_names = set()
            for row in box.itertuples(index=False):
                if row.team_abbr == abbr and row.date in last1 \
                        and float(row.minutes_f) > 0:
                    core_names.add(S.surname(row.name))
            w = t1idx.loc[(gid, tid)]
            t1w = {"w_competitive": float(w["w_competitive"]),
                   "w_blowout": float(w["w_blowout"]),
                   "w_ot": float(w["w_ot"]),
                   "ot_regime_total": float(w["ot_regime_total"])}
            roster, core_keys = [], set()
            seen = set()
            # actual players (archive rows) + core extras by surname
            actual = {int(r.person_id): r for r in team.itertuples(index=False)}
            extra_surnames = core_names - {
                pid2surname.get(pid, "") for pid in actual}
            members = list(actual)
            # map core-extra surnames to person_ids via snapshot surnames
            name2pid = {}
            for pid, sn in pid2surname.items():
                if sn in extra_surnames:
                    g = pg_by_person.get(pid)
                    if g is not None and int(g["team_id"].iloc[-1]) == tid:
                        name2pid[sn] = pid
            members += [p for p in name2pid.values() if p not in actual]
            for pid in members:
                g = snap_by_person.get(pid)
                if g is None:
                    continue
                prior = g[g["game_date"] <= gdate]
                if not len(prior):
                    continue
                min_mu = float(prior["min_mu"].iloc[-1])
                gp = pg_by_person.get(pid)
                pre = None
                if gp is not None:
                    after = gp[gp["game_date"] >= gdate]
                    if len(after):
                        pre = after["started_ewm_pre"].iloc[0]
                role = (pre >= 0.5) if pre is not None and pd.notna(pre) \
                    else (min_mu >= 22.0)
                roster.append({"key": pid, "min_mu": min_mu,
                               "role_starter": bool(role)})
                seen.add(pid)
            if not roster:
                continue
            # core keys: actual players are always scored; the core set
            # for normalization = last-3 surnames present in the roster
            core_pids = {pid for pid in seen
                         if pid2surname.get(pid, "") in core_names}
            built = S.t2_components(roster, fitres, t1w, pooled_sd,
                                    core_keys=core_pids or None)
            for b in built:
                if b["key"] not in actual:
                    continue
                fwd = (b["w_competitive"] * b["mu_comp"]
                       + b["w_blowout"] * b["mu_blow"]
                       + b["w_ot"] * b["mu_ot"])
                rr = t2idx.loc[(gid, b["key"])]
                arc = (float(rr["w_competitive"]) * float(rr["mu_comp"])
                       + float(rr["w_blowout"]) * float(rr["mu_blow"])
                       + float(rr["w_ot"]) * float(rr["mu_ot"]))
                diffs.append(abs(fwd - arc))
    diffs = np.array(diffs)
    check("roster_rule_effect", len(diffs) > 100 and float(diffs.mean()) < 2.5,
          f"{len(diffs)} played players over 10 games, mean |delta mixture "
          f"minutes| = {float(diffs.mean()):.3f}, p90 = "
          f"{float(np.quantile(diffs, 0.9)):.3f}")


if __name__ == "__main__":
    check_core_math()
    check_priors_chain()
    check_t1()
    check_t2()
    check_poss()
    check_roster_rule()
    n_pass = sum(1 for v in results.values() if v["pass"])
    print(f"\n{sum(len([1]) for _ in [0]) and n_pass}/{len(results)} checks passed")
    raise SystemExit(0 if n_pass == len(results) else 1)
