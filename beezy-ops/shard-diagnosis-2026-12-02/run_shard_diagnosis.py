#!/usr/bin/env python3
"""
SHARD_TAXONOMY v1.0 — RUL-20261202-E live-case reads.
HISTORICAL_DIAGNOSIS_ONLY. Read-only on banked predictions. No refitting.
READ 1: NHL goals-engine rates baseline (engine_p_ml vs mkt_p_ml close), axes A1/E3/D3/C1.
READ 2: CBB-GL ratings core WITHOUT availability delta (p_nodelta), axes D3/B1/B3, defensive.
"""
import json
import numpy as np
import pandas as pd
from scipy import stats

EPS = 1e-12
OUT = "/home/hatch/workspace/beezy/shard-diagnosis-2026-12-02"
GL = "/home/hatch/workspace/beezy/gl-wave3/outputs"

# ---------------------------------------------------------------- metrics ---
def logloss(p, y):
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))

def ece(p, y, n_bins=10):
    p = np.asarray(p, float); y = np.asarray(y, float)
    n = len(p)
    if n == 0:
        return np.nan
    if n < 400:
        n_bins = 5
    qs = np.quantile(p, np.linspace(0, 1, n_bins + 1))
    qs[0], qs[-1] = -np.inf, np.inf
    idx = np.clip(np.searchsorted(qs, p, side="right") - 1, 0, n_bins - 1)
    tot = 0.0
    for b in range(n_bins):
        m = idx == b
        if m.sum() == 0:
            continue
        tot += (m.sum() / n) * abs(p[m].mean() - y[m].mean())
    return float(tot)

def calib_slope(p, y):
    """Logistic calibration slope: y ~ a + b*logit(p), fit by IRLS."""
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    x = np.log(p / (1 - p))
    X = np.column_stack([np.ones_like(x), x])
    beta = np.zeros(2)
    for _ in range(100):
        eta = X @ beta
        mu = 1 / (1 + np.exp(-eta))
        W = np.clip(mu * (1 - mu), 1e-10, None)
        z = eta + (y - mu) / W
        XtW = X.T * W
        try:
            beta_new = np.linalg.solve(XtW @ X, XtW @ z)
        except np.linalg.LinAlgError:
            return np.nan
        if np.max(np.abs(beta_new - beta)) < 1e-10:
            beta = beta_new
            break
        beta = beta_new
    return float(beta[1])

def bh_q(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    order = np.argsort(p)
    q = np.empty(n)
    ranked = p[order] * n / (np.arange(n) + 1)
    q_sorted = np.minimum.accumulate(ranked[::-1])[::-1]
    q[order] = np.clip(q_sorted, 0, 1)
    return q

def holm(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    order = np.argsort(p)
    adj = np.empty(n)
    running = 0.0
    for i, idx in enumerate(order):
        running = max(running, (n - i) * p[idx])
        adj[idx] = min(running, 1.0)
    return adj

def bucket_stats(df, p_model, p_base, ycol="y"):
    """Paired shard reporting contract on one bucket (one row per game)."""
    y = df[ycol].to_numpy(float)
    pm = df[p_model].to_numpy(float)
    pb = df[p_base].to_numpy(float)
    ll_m = logloss(pm, y); ll_b = logloss(pb, y)
    d = ll_b - ll_m  # positive = model wins
    n = len(df)
    gain = float(d.mean()) if n else np.nan
    se = float(d.std(ddof=1) / np.sqrt(n)) if n > 1 else np.nan
    z = gain / se if se and se > 0 else np.nan
    p_raw = float(2 * (1 - stats.norm.cdf(abs(z)))) if np.isfinite(z) else np.nan
    bias = pm - y
    bias_se = float(bias.std(ddof=1) / np.sqrt(n)) if n > 1 else np.nan
    blends = {}
    for w in (0.10, 0.15, 0.20, 0.25):
        pbl = (1 - w) * pb + w * pm
        bd = ll_b - logloss(pbl, y)
        bse = float(bd.std(ddof=1) / np.sqrt(n)) if n > 1 else np.nan
        blends[f"{w:.2f}"] = {
            "uplift": float(bd.mean()) if n else np.nan,
            "uplift_se_cluster": bse,
            "uplift_lb95": float(bd.mean() - 1.96 * bse) if n > 1 else np.nan,
        }
    return {
        "n_rows": int(n),
        "n_games": int(df["game_id"].nunique()),
        "ll_model": float(ll_m.mean()) if n else np.nan,
        "ll_baseline": float(ll_b.mean()) if n else np.nan,
        "paired_ll_gain": gain,
        "paired_ll_se_cluster": se,
        "z_cluster": float(z) if np.isfinite(z) else np.nan,
        "p_raw": p_raw,
        "ece": ece(pm, y),
        "slope": calib_slope(pm, y) if n > 20 else np.nan,
        "slope_consensus": calib_slope(pb, y) if n > 20 else np.nan,
        "bias_pp": float(100 * bias.mean()) if n else np.nan,
        "bias_se_cluster": bias_se,
        "blend_uplift_vs_baseline": blends,
    }

def wald_het(bucket_rows):
    """Wald test of equal paired gains across EVALUATED buckets."""
    rows = [r for r in bucket_rows if r["status"] == "EVALUATED"]
    if len(rows) < 2:
        return np.nan, np.nan
    g = np.array([r["paired_ll_gain"] for r in rows])
    v = np.array([r["paired_ll_se_cluster"] ** 2 for r in rows])
    if np.any(~np.isfinite(v)) or np.any(v <= 0):
        return np.nan, np.nan
    w = 1.0 / v
    gbar = float((w * g).sum() / w.sum())
    W = float((w * (g - gbar) ** 2).sum())
    return W, float(1 - stats.chi2.cdf(W, len(rows) - 1))

# =============================================================== READ 1 NHL ==
nhl = pd.read_parquet(f"{GL}/nhl_graded.parquet").copy()
nhl["y"] = nhl["home_win"]

# --- team identity + schedule from the goalie box bank (covers all 1,394 games).
# NOTE: an earlier draft joined the HF closing file on (date, rounded close prob);
# that key collides on 27 dates and silently corrupted the frame. The goalie bank
# carries (game_id, team_id, opp_team_id) directly, so no fuzzy join is needed.
gg_all = pd.read_parquet("/home/hatch/workspace/beezy/nhl-danger/out/goalie_game_danger.parquet")
gg_all["date"] = pd.to_datetime(gg_all["date"])
sched = (gg_all[gg_all["game_id"].isin(nhl["game_id"])]
         .drop_duplicates(["game_id", "team_id"])[["game_id", "date", "team_id", "opp_team_id"]]
         .sort_values(["date", "game_id", "team_id"]).reset_index(drop=True))
assert sched.groupby("game_id")["team_id"].nunique().eq(2).all(), "schedule team pairs broken"
team_join_rate = float(nhl["game_id"].isin(sched["game_id"]).mean())

# --- D3: games played before this game (min of two teams), from the bank schedule ---
gp = {}
gp_map = {}
for gid, grp in sched.groupby("game_id", sort=False):
    t1, t2 = grp["team_id"].tolist()
    gp_map[gid] = (gp.get(t1, 0), gp.get(t2, 0))
    gp[t1] = gp.get(t1, 0) + 1
    gp[t2] = gp.get(t2, 0) + 1
nhl["gp_min"] = nhl["game_id"].map(lambda g: min(gp_map[g]))
def d3_nhl(r):
    if r["season_type"] != "regular":
        return "LATE_POST"
    if r["gp_min"] <= 19:
        return "EARLY"
    if r["gp_min"] <= 61:
        return "MID"
    return "LATE_POST"
nhl["D3"] = nhl.apply(d3_nhl, axis=1)

# --- C1: disagreement band on home side ---
nhl["d"] = (nhl["engine_p_ml"] - nhl["mkt_p_ml"]).abs()
def c1(d):
    if d < 0.025: return "DEAD_ZONE"
    if d <= 0.060: return "MODERATE_EDGE"
    if d <= 0.100: return "LARGE_DISAGREE"
    return "EXTREME_DIVERGE"
nhl["C1"] = nhl["d"].map(c1)

# --- A1 diagnosis form: realized starter identity from goalie box bank ---
gg = pd.read_parquet("/home/hatch/workspace/beezy/nhl-danger/out/goalie_game_danger.parquet")
gg = gg[gg["game_id"].isin(nhl["game_id"])].copy()
gg["date"] = pd.to_datetime(gg["date"])
# game goalie per (game, team) = most shots against
gg = gg.sort_values(["game_id", "team_id", "shots_against", "saves"],
                    ascending=[True, True, False, False])
game_goalie = gg.drop_duplicates(["game_id", "team_id"], keep="first")[
    ["game_id", "date", "team_id", "player_id", "shots_against"]]
# primary-to-date: most prior games as game goalie for the team (strictly earlier dates)
game_goalie = game_goalie.sort_values(["date", "game_id"]).reset_index(drop=True)
starts = {}   # (team_id, player_id) -> prior starts
cum_sa = {}   # (team_id, player_id) -> prior shots against
prim_flag, team_games_seen = [], {}
for _, r in game_goalie.iterrows():
    t = r["team_id"]
    prior = {p: c for (tt, p), c in starts.items() if tt == t}
    if not prior:
        prim_flag.append("UNCONFIRMED")
    else:
        mx = max(prior.values())
        cands = [p for p, c in prior.items() if c == mx]
        if len(cands) > 1:
            sa = {p: cum_sa.get((t, p), 0) for p in cands}
            mxsa = max(sa.values())
            cands = [p for p in cands if sa[p] == mxsa]
        if len(cands) != 1:
            prim_flag.append("UNCONFIRMED")
        elif cands[0] == r["player_id"]:
            prim_flag.append("PRIMARY")
        else:
            prim_flag.append("BACKUP")
    starts[(t, r["player_id"])] = starts.get((t, r["player_id"]), 0) + 1
    cum_sa[(t, r["player_id"])] = cum_sa.get((t, r["player_id"]), 0) + r["shots_against"]
game_goalie["starter_class"] = prim_flag
piv = game_goalie.pivot_table(index="game_id", columns="starter_class",
                              values="team_id", aggfunc="count", fill_value=0)
def a1_game(gid):
    if gid not in piv.index:
        return "UNCONFIRMED"
    row = piv.loc[gid]
    if row.get("UNCONFIRMED", 0) > 0 or row.sum() < 2:
        return "UNCONFIRMED"
    if row.get("BACKUP", 0) > 0:
        return "BACKUP_STARTING"
    return "CONFIRMED_STARTER"
nhl["A1"] = nhl["game_id"].map(a1_game)

# pooled sanity: engine vs close
pooled = bucket_stats(nhl, "engine_p_ml", "mkt_p_ml")

read1 = {
    "taxonomy": "SHARD_TAXONOMY v1.0",
    "run_type": "HISTORICAL_DIAGNOSIS_ONLY",
    "family": "MOD-NHL-GL-v1 goals-engine rates baseline (engine_p_ml) vs closing consensus (mkt_p_ml)",
    "note_dc": "Dixon-Coles full spec PERMANENTLY KILLED per RUL-20261202-E; not graded by shards.",
    "team_schedule_join_rate": team_join_rate,
    "pooled": pooled,
    "axes": {},
}
axis_defs = {
    "A1": ["CONFIRMED_STARTER", "BACKUP_STARTING", "UNCONFIRMED"],
    "D3": ["EARLY", "MID", "LATE_POST"],
    "C1": ["DEAD_ZONE", "MODERATE_EDGE", "LARGE_DISAGREE", "EXTREME_DIVERGE"],
}
for axis, buckets in axis_defs.items():
    rows = []
    for b in buckets:
        sub = nhl[nhl[axis] == b]
        s = bucket_stats(sub, "engine_p_ml", "mkt_p_ml")
        s["axis"] = axis; s["bucket"] = b
        s["status"] = "EVALUATED" if s["n_games"] >= 200 else "THIN"
        rows.append(s)
    W, p_het = wald_het(rows)
    read1["axes"][axis] = {"buckets": rows, "wald_W": W, "p_axis_het": p_het}
read1["axes"]["E3"] = {
    "status": "NOT GRADEABLE ON THIS BANK",
    "reason": ("Graded rows are closing-line grades (HF closing file); the bank carries no "
               "eval_ts or open-price engine rows, so time-to-tip cannot vary. No eval "
               "timestamps were fabricated."),
    "buckets": [],
    "p_axis_het": None,
}
# Holm across axes with a het test (A1, D3, C1); E3 untestable
testable = [a for a in ("A1", "D3", "C1") if read1["axes"][a]["p_axis_het"] is not None
            and np.isfinite(read1["axes"][a]["p_axis_het"])]
adj = holm([read1["axes"][a]["p_axis_het"] for a in testable])
for a, pa in zip(testable, adj):
    read1["axes"][a]["p_axis_het_holm"] = float(pa)
# BH q across all non-THIN shards in the run
all_rows = [r for a in axis_defs for r in read1["axes"][a]["buckets"] if r["status"] == "EVALUATED"]
qs = bh_q([r["p_raw"] for r in all_rows])
for r, q in zip(all_rows, qs):
    r["q_bh"] = float(q)
for a in axis_defs:
    for r in read1["axes"][a]["buckets"]:
        if "q_bh" not in r:
            r["q_bh"] = None

# pass bar evaluation
bar = []
for a in testable:
    ax = read1["axes"][a]
    het_ok = ax.get("p_axis_het_holm", 1.0) <= 0.05
    for r in ax["buckets"]:
        if r["status"] != "EVALUATED":
            continue
        blend_ok = any(v["uplift"] > 0 for v in r["blend_uplift_vs_baseline"].values())
        checks = {
            "axis_het_holm_le_0.05": bool(het_ok),
            "n_games_ge_200": r["n_games"] >= 200,
            "paired_ll_gain_ge_0.0030": r["paired_ll_gain"] >= 0.0030,
            "z_cluster_ge_2.50": (r["z_cluster"] or -9) >= 2.50,
            "slope_ge_0.85_slope_consensus": (r["slope"] or -9) >= 0.85 * (r["slope_consensus"] or 9),
            "positive_blend_uplift_w_0.10_0.25": bool(blend_ok),
        }
        checks["ALL"] = all(checks.values())
        bar.append({"axis": a, "bucket": r["bucket"], **checks})
read1["pass_bar"] = bar
read1["verdict_pass"] = any(b["ALL"] for b in bar)

with open(f"{OUT}/read1_nhl_engine_shards.json", "w") as f:
    json.dump(read1, f, indent=1, default=float)

# =============================================================== READ 2 CBB ==
cbb_all = pd.read_parquet(f"{GL}/cbb_graded.parquet")
cbb = cbb_all[(cbb_all["graded"]) & (cbb_all["season"].isin([2025, 2026]))].copy()
cbb["y"] = cbb["home_win"]
cbb = cbb.sort_values(["season", "date", "game_id"]).reset_index(drop=True)

# D3: team games played before the game, within season, from the full games bank
seq = cbb_all.sort_values(["season", "date", "game_id"])
gp = {}
key2gp = {}
for _, r in seq.iterrows():
    key = (r["season"], r["game_id"])
    key2gp[key] = (gp.get((r["season"], r["home_id"]), 0),
                   gp.get((r["season"], r["away_id"]), 0))
    gp[(r["season"], r["home_id"])] = gp.get((r["season"], r["home_id"]), 0) + 1
    gp[(r["season"], r["away_id"])] = gp.get((r["season"], r["away_id"]), 0) + 1
cbb["gp_min"] = [min(key2gp[(s, g)]) for s, g in zip(cbb["season"], cbb["game_id"])]
def d3_cbb(v):
    if v <= 11: return "EARLY_NONCONF"
    if v <= 25: return "MID_CONF"
    return "LATE_TOURNEY"
cbb["D3"] = cbb["gp_min"].map(d3_cbb)

cbb["abs_spread_torvik"] = cbb["pred_margin_torvik"].abs()
def b1(v):
    if v <= 4.5: return "PICKEM"
    if v <= 11.5: return "MODERATE"
    return "BLOWOUT"
cbb["B1"] = cbb["abs_spread_torvik"].map(b1)

def b3(p):
    if p < 0.15: return "TAIL_LOW"
    if p < 0.35: return "DOG_BAND"
    if p <= 0.65: return "CORE_BAND"
    if p <= 0.85: return "FAV_BAND"
    return "TAIL_HIGH"
cbb["B3"] = cbb["p_torvik"].map(b3)

def cbb_bucket(sub, pcol="p_nodelta"):
    y = sub["y"].to_numpy(float); p = sub[pcol].to_numpy(float)
    bias = p - y
    n = len(sub)
    return {
        "n_rows": int(n),
        "n_games": int(sub["game_id"].nunique()),
        "ece": ece(p, y),
        "ece_error_mass": float(n * ece(p, y)),
        "slope": calib_slope(p, y) if n > 20 else np.nan,
        "bias_pp": float(100 * bias.mean()) if n else np.nan,
        "bias_se_cluster": float(bias.std(ddof=1) / np.sqrt(n)) if n > 1 else np.nan,
        "ll_model": float(logloss(p, y).mean()) if n else np.nan,
    }

pooled_full = cbb_bucket(cbb, "p_full")
pooled_nodelta = cbb_bucket(cbb, "p_nodelta")
read2 = {
    "taxonomy": "SHARD_TAXONOMY v1.0",
    "run_type": "HISTORICAL_DIAGNOSIS_ONLY",
    "family": "MOD-CBB-GL-v1 ratings core WITHOUT availability delta (p_nodelta); defensive diagnosis only",
    "population": "graded rows, seasons 2025+2026 (the population behind the pooled ECE 0.0244 Tier-2 read)",
    "spread_proxy": "B1 uses |pred_margin_torvik| (Torvik-prior-implied spread); no CBB market spread archive exists.",
    "price_proxy": "B3 bands p_torvik (Torvik-prior home win probability) as the market-price proxy; no CBB closing archive exists.",
    "pooled_p_full_check": pooled_full,
    "pooled_p_nodelta": pooled_nodelta,
    "axes": {},
}
for axis, buckets in {"D3": ["EARLY_NONCONF", "MID_CONF", "LATE_TOURNEY"],
                      "B1": ["PICKEM", "MODERATE", "BLOWOUT"],
                      "B3": ["TAIL_LOW", "DOG_BAND", "CORE_BAND", "FAV_BAND", "TAIL_HIGH"]}.items():
    rows = []
    tot_mass = sum(cbb_bucket(cbb[cbb[axis] == b])["ece_error_mass"] for b in buckets)
    for b in buckets:
        s = cbb_bucket(cbb[cbb[axis] == b])
        s["axis"] = axis; s["bucket"] = b
        s["ece_error_mass_share"] = float(s["ece_error_mass"] / tot_mass) if tot_mass else np.nan
        rows.append(s)
    read2["axes"][axis] = {"buckets": rows}

with open(f"{OUT}/read2_cbb_nodelta_shards.json", "w") as f:
    json.dump(read2, f, indent=1, default=float)

# ----------------------------------------------------------------- console --
print("Team schedule join rate:", team_join_rate)
print("NHL pooled engine vs close:", {k: pooled[k] for k in
      ("n_games", "ll_model", "ll_baseline", "paired_ll_gain", "z_cluster", "ece", "slope", "slope_consensus", "bias_pp")})
for a in ("A1", "D3", "C1"):
    ax = read1["axes"][a]
    print(a, "p_het=", ax["p_axis_het"], "holm=", ax.get("p_axis_het_holm"))
    for r in ax["buckets"]:
        print("  ", r["bucket"], r["status"], "n=", r["n_games"], "gain=", round(r["paired_ll_gain"], 5),
              "z=", round(r["z_cluster"], 2) if np.isfinite(r["z_cluster"]) else None,
              "ece=", round(r["ece"], 4), "slope=", round(r["slope"], 3), "slopeC=", round(r["slope_consensus"], 3),
              "bias=", round(r["bias_pp"], 2))
print("NHL pass bar any:", read1["verdict_pass"])
for b in bar:
    print("  bar:", b)
print("CBB pooled full:", {k: round(v, 4) if isinstance(v, float) else v for k, v in pooled_full.items()})
print("CBB pooled nodelta:", {k: round(v, 4) if isinstance(v, float) else v for k, v in pooled_nodelta.items()})
for a, ax in read2["axes"].items():
    for r in ax["buckets"]:
        print(a, r["bucket"], "n=", r["n_rows"], "ece=", round(r["ece"], 4),
              "mass_share=", round(r["ece_error_mass_share"], 3), "slope=", round(r["slope"], 3),
              "bias=", round(r["bias_pp"], 2), "+-", round(r["bias_se_cluster"] * 100, 2))
