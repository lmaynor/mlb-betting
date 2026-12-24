"""CBB props extension: outcome + feature layer and the Action Network priced panel.

Inputs (paths via env, all local, read-only):
  CBBEXT_RAW  dir with sportsdataverse player_box_*/team_box_*/mbb_schedule_* parquet (fetch_raw.py)
  CBBEXT_AN   dir with Action Network NCAAB prop day files already concatenated:
              an_assists.parquet, an_threes.parquet, an_points.parquet (fetch_inputs.sh + concat in this file)
  CBBEXT_WORK output dir (large parquet stay out of git)

Outputs in CBBEXT_WORK:
  outcomes.parquet   one row per player-game with leak-safe pre-game features for ast / fg3m / stl / blk
  an_panel_<stat>.parquet  AN consensus close/open main-line pair per player-game, matched to ESPN ids
  an_match_report.json
"""
import glob
import json
import os
import re
import sys
import unicodedata

import numpy as np
import pandas as pd

RAW = os.environ["CBBEXT_RAW"]
ANDIR = os.environ["CBBEXT_AN"]
WORK = os.environ["CBBEXT_WORK"]
os.makedirs(WORK, exist_ok=True)

STATS = {"ast": "assists", "fg3m": "three_point_field_goals_made", "stl": "steals", "blk": "blocks"}


def season_label(y):
    return f"{y - 1}-{str(y)[2:]}"


# ------------------------------------------------------------------ outcomes
def load_outcomes():
    pb = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(f"{RAW}/player_box_*.parquet"))], ignore_index=True)
    pb = pb[pb.athlete_id.notna()].copy()
    pb["athlete_id"] = pb.athlete_id.astype("int64")
    pb = pb.drop_duplicates(["game_id", "athlete_id"], keep="first")
    out = pd.DataFrame({
        "game_id": pb.game_id.astype("int64"), "season": pb.season.astype(int),
        "season_label": pb.season.map(season_label), "game_date": pd.to_datetime(pb.game_date),
        "athlete_id": pb.athlete_id, "name": pb.athlete_display_name, "team_id": pb.team_id.astype("int64"),
        "opp_id": pb.opponent_team_id.astype("int64"), "home_away": pb.home_away,
        "minutes": pb.minutes, "starter": pb.starter.astype(bool), "dnp_flag": pb.did_not_play.astype(bool),
        "pts": pb.points, "reb": pb.rebounds, "tov": pb.turnovers,
        "ast": pb.assists, "fg3m": pb.three_point_field_goals_made, "stl": pb.steals, "blk": pb.blocks,
    })
    out["played"] = (~out.dnp_flag) & (out.minutes.fillna(0) > 0)
    for c in ["ast", "fg3m", "stl", "blk"]:
        out[c] = out[c].fillna(0.0)
    out.loc[~out.played, ["ast", "fg3m", "stl", "blk"]] = 0.0
    return out.sort_values(["athlete_id", "game_date", "game_id"]).reset_index(drop=True)


def team_factors(out):
    tb = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(f"{RAW}/team_box_*.parquet"))], ignore_index=True)
    tb = tb.drop_duplicates(["game_id", "team_id"])
    t = pd.DataFrame({
        "game_id": tb.game_id.astype("int64"), "team_id": tb.team_id.astype("int64"),
        "opp_id": tb.opponent_team_id.astype("int64"), "game_date": pd.to_datetime(tb.game_date),
        "season": tb.season.astype(int), "fga": tb.field_goals_attempted, "fta": tb.free_throws_attempted,
        "orb": tb.offensive_rebounds, "tov": tb.turnovers, "ast": tb.assists, "fg3m": tb.three_point_field_goals_made,
    })
    t["season_label"] = t.season.map(season_label)
    t["poss"] = t.fga + 0.44 * t.fta - t.orb + t.tov
    gm = out[out.played].groupby(["game_id", "team_id"]).minutes.sum().div(5.0).rename("game_min").reset_index()
    t = t.merge(gm, on=["game_id", "team_id"], how="left")
    t["game_min"] = t.game_min.clip(40, 70).fillna(40.0)
    opp = t[["game_id", "team_id", "poss", "ast", "fg3m"]].rename(
        columns={"team_id": "opp_id", "poss": "opp_poss", "ast": "opp_ast", "fg3m": "opp_fg3m"})
    t = t.merge(opp, on=["game_id", "opp_id"], how="left")
    t = t[(t.poss > 30) & (t.opp_poss > 30)].copy()
    t["poss40"] = t.poss / (t.game_min / 40.0)
    # context metrics (all per possession)
    t["m_pace"] = t.poss40
    t["m_ast_def"] = t.opp_ast / t.opp_poss          # assists this defense allows per opp possession
    t["m_fg3m_def"] = t.opp_fg3m / t.opp_poss        # threes this defense allows per opp possession
    t["m_to_off"] = t.tov / t.poss                   # this offense's turnover rate
    t["m_fga_off"] = t.fga / t.poss                  # this offense's shot volume per possession
    metrics = ["m_pace", "m_ast_def", "m_fg3m_def", "m_to_off", "m_fga_off"]
    t = t.sort_values(["team_id", "game_date", "game_id"]).reset_index(drop=True)
    labels = sorted(t.season_label.unique())
    prev = {s: labels[i - 1] for i, s in enumerate(labels) if i > 0}
    lg = t.groupby("season_label")[metrics].mean()
    tp = t.groupby(["team_id", "season_label"])[metrics].mean()
    g = t.groupby(["team_id", "season_label"], sort=False)
    t["n_prior"] = g.cumcount()
    for m in metrics:
        t[f"s_{m}"] = g[m].cumsum() - t[m]
    res = {}
    for m in metrics:
        pl = t.season_label.map(prev)
        lgm = pl.map(lg[m].to_dict())
        lgm = lgm.fillna(t.season_label.map(lg[m].to_dict()))   # 2021-22 only: own-season league mean
        key = list(zip(t.team_id, pl))
        tpm = pd.Series([tp[m].get(k, np.nan) for k in key], index=t.index)
        base = tpm.fillna(lgm)
        res[f"rel_{m}"] = ((t[f"s_{m}"] + 4 * base) / (t.n_prior + 4)) / lgm
    for k, v in res.items():
        t[k] = v
    return t[["game_id", "team_id"] + [f"rel_{m}" for m in metrics]]


def player_features(out, tf):
    labels = sorted(out.season_label.unique())
    prev = {s: labels[i - 1] for i, s in enumerate(labels) if i > 0}
    p = out[out.played]
    ps = p.groupby(["athlete_id", "season_label"]).agg(
        sum_min=("minutes", "sum"), n_played=("minutes", "size"),
        **{f"sum_{c}": (c, "sum") for c in STATS}).reset_index()
    ps["next"] = ps.season_label.map({v: k for k, v in prev.items()})
    ps = ps.dropna(subset=["next"])
    pbase = pd.DataFrame({"athlete_id": ps.athlete_id, "season_label": ps.next,
                          "prev_min": ps.sum_min / ps.n_played,
                          **{f"prev_{c}": ps[f"sum_{c}"] / ps.sum_min for c in STATS}}).set_index(["athlete_id", "season_label"])
    # strictly-prior within-season cumulative sums
    g = out.groupby(["athlete_id", "season_label"], sort=False)
    out["n_prior_rows"] = g.cumcount()
    out["dnp_prior"] = g.dnp_flag.cumsum() - out.dnp_flag
    # played-only values with zeros on DNP rows: cumsum over NaN rows would return NaN for the DNP row itself
    keys = [out.athlete_id, out.season_label]
    pm = out.minutes.where(out.played, 0.0).fillna(0.0)
    out["sum_min_prior"] = pm.groupby(keys).cumsum() - pm
    for c in STATS:
        pc_ = out[c].where(out.played, 0.0).fillna(0.0)
        out[f"sum_{c}_prior"] = pc_.groupby(keys).cumsum() - pc_
    out["n_played_prior"] = out.groupby(keys).played.cumsum() - out.played
    out = out.join(pbase, on=["athlete_id", "season_label"])
    first = labels[0]
    lgr = {c: float(p[p.season_label == first][c].sum() / p[p.season_label == first].minutes.sum()) for c in STATS}
    lg_min = float(p[p.season_label == first].minutes.mean())
    out["exp_min"] = (out.sum_min_prior + 4 * out.prev_min.fillna(lg_min)) / (out.n_played_prior + 4)
    for c in STATS:
        base = out[f"prev_{c}"].fillna(lgr[c])
        out[f"rate_{c}"] = (out[f"sum_{c}_prior"] + 120 * base) / (out.sum_min_prior + 120)
    out["dnp_prob"] = (out.dnp_prior + 0.5) / (out.n_prior_rows + 25)
    # team context: own and opponent rel metrics
    own = tf.rename(columns={c: f"t_{c}" for c in tf.columns if c.startswith("rel_")})
    opp = tf.rename(columns={"team_id": "opp_id", **{c: f"o_{c}" for c in tf.columns if c.startswith("rel_")}})
    out = out.merge(own, on=["game_id", "team_id"], how="left").merge(opp, on=["game_id", "opp_id"], how="left")
    out["game_pace_rel"] = (out.t_rel_m_pace.fillna(1.0) + out.o_rel_m_pace.fillna(1.0)) / 2.0
    out["ctx_ast"] = out.o_rel_m_ast_def.fillna(1.0)
    out["ctx_fg3m"] = out.o_rel_m_fg3m_def.fillna(1.0)
    out["ctx_stl"] = out.o_rel_m_to_off.fillna(1.0)
    out["ctx_blk"] = out.o_rel_m_fga_off.fillna(1.0)
    keep = ["game_id", "season", "season_label", "game_date", "athlete_id", "name", "team_id", "opp_id", "home_away",
            "minutes", "starter", "dnp_flag", "played", "pts", "reb", "tov"] + list(STATS) + \
           ["exp_min", "dnp_prob", "game_pace_rel", "n_played_prior"] + [f"rate_{c}" for c in STATS] + \
           [f"ctx_{c}" for c in STATS]
    return out[keep].reset_index(drop=True)


# ------------------------------------------------------------------ AN priced panel
def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[.'`,-]", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", s)
    return re.sub(r"\s+", " ", s).strip()


def power_devig(po, pu):
    """two-way power devig: exponent k with po^k + pu^k = 1; returns fair p_over."""
    po = np.asarray(po, float)
    pu = np.asarray(pu, float)
    lo, hi = np.full_like(po, 0.2), np.full_like(po, 6.0)
    for _ in range(60):
        k = (lo + hi) / 2
        s = po ** k + pu ** k
        lo = np.where(s > 1, k, lo)
        hi = np.where(s > 1, hi, k)
    k = (lo + hi) / 2
    return po ** k / (po ** k + pu ** k)


def imp(odds):
    o = np.asarray(odds, float)
    return np.where(o > 0, 100.0 / (o + 100.0), -o / (-o + 100.0))


def build_an(out):
    frames = {m: pd.read_parquet(f"{ANDIR}/an_{m}.parquet") for m in ["assists", "threes", "points", "rebounds"]}
    allp = pd.concat([f[["date", "event_id", "player_name", "start_time"]] for f in frames.values()]).drop_duplicates()
    allp["nk"] = allp.player_name.map(norm_name)
    allp["et_date"] = (pd.to_datetime(allp.start_time, utc=True).dt.tz_convert("America/New_York")
                       .dt.tz_localize(None).dt.normalize())
    ev = allp.groupby("event_id").agg(et_date=("et_date", "min"), names=("nk", lambda s: set(s))).reset_index()
    out = out.copy()
    out["nk"] = out.name.map(norm_name)
    gnames = out.groupby("game_id").agg(gd=("game_date", "first"), names=("nk", lambda s: set(s))).reset_index()
    by_date = {d: g for d, g in gnames.groupby("gd")}
    emap = {}
    for r in ev.itertuples():
        best = (0, None)
        for dd in (r.et_date - pd.Timedelta(days=1), r.et_date, r.et_date + pd.Timedelta(days=1)):
            g = by_date.get(dd)
            if g is None:
                continue
            for gid, nm in zip(g.game_id, g.names):
                sc = len(r.names & nm)
                if sc > best[0]:
                    best = (sc, gid)
        if best[1] is not None and best[0] >= 2 and best[0] >= 0.5 * len(r.names):
            emap[r.event_id] = int(best[1])
    rep = {"an_events": int(len(ev)), "events_matched": len(emap)}
    key = out.set_index(["game_id", "nk"])[["athlete_id"]]
    key = key[~key.index.duplicated(keep=False)]
    panels = {}
    for m, stat in [("assists", "ast"), ("threes", "fg3m"), ("points", "pts"), ("rebounds", "reb")]:
        f = frames[m]
        f = f[f.book_id.isin([15, 30])].copy()
        f["game_id"] = f.event_id.map(emap)
        f["nk"] = f.player_name.map(norm_name)
        f = f.dropna(subset=["game_id"])
        f["game_id"] = f.game_id.astype("int64")
        f["p_imp"] = imp(f.odds)
        piv = f.pivot_table(index=["game_id", "nk", "event_id", "book_id", "line"], columns="side", values="p_imp",
                            aggfunc="first").reset_index().dropna(subset=["over", "under"])
        piv["p_over_fair"] = power_devig(piv.over, piv.under)
        piv["hold"] = piv.over + piv.under - 1.0
        piv["snapshot"] = np.where(piv.book_id == 15, "close", "open")
        piv = piv.join(key, on=["game_id", "nk"])
        n0 = len(piv)
        piv = piv.dropna(subset=["athlete_id"])
        piv["athlete_id"] = piv.athlete_id.astype("int64")
        rep[f"{m}_pairs"] = int(n0)
        rep[f"{m}_pairs_joined"] = int(len(piv))
        dts = out[["game_id", "game_date", "season_label"]].drop_duplicates("game_id")
        piv = piv.merge(dts, on="game_id", how="left")
        cols = ["game_id", "athlete_id", "game_date", "season_label", "snapshot", "line", "p_over_fair", "hold", "over", "under"]
        panels[stat] = piv[cols]
        panels[stat].to_parquet(f"{WORK}/an_panel_{stat}.parquet", index=False)
    json.dump(rep, open(f"{WORK}/an_match_report.json", "w"), indent=1)
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    out = load_outcomes()
    print("player-games", len(out), flush=True)
    tf = team_factors(out)
    out = player_features(out, tf)
    out.to_parquet(f"{WORK}/outcomes.parquet", index=False)
    print("outcomes written", out.shape, flush=True)
    build_an(out)
