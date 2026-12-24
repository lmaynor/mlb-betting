"""MOD-PER-v2: refit of the NBA Q1 / 1H period-lines model (MOD-13 / v1).

Pre-registered in ../PREREGISTRATION.md (committed before any v2 holdout
grading). UNVALIDATED, shadow-grade. No edge claimed.

This module reuses v1's functions unchanged (imported from
beezy-ops/mod-per-v1/code/build.py) and adds exactly two switchable changes:

  c1  recency-weighted fit: weights 0.5^(|d - anchor| / 365d), mean-normalised,
      applied to slice regressions, shrunk team adjustments and residual
      covariances. Anchor = fit cutoff (final fit) or first date of the block
      being predicted (OOF folds, split-half scale selection).
  c2  over-surface calibration is a 1-parameter logit shift (slope fixed at 1)
      instead of the 2-parameter Platt.

Variants: v1ref (neither; must reproduce v1's committed metrics exactly),
v2 (c1+c2, carries the verdict), c1only, c2only (diagnostic ablations).
"""
import importlib.util
import json
import os
import resource
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import optimize, stats

HERE = Path(__file__).resolve().parent
V1DIR = HERE.parent.parent / "mod-per-v1"
OUT = HERE.parent / "outputs"
DATA = Path(os.environ.get("PERV2_DATA",
                           "/private/tmp/claude-501/s/162721301004/scratchpad/perv2/data"))
WORK = Path(os.environ.get("PERV2_WORK", str(DATA.parent / "v2work")))

HALF_LIFE_DAYS = 365.0
HOLD_END = pd.Timestamp("2026-10-01")  # holdout is [2024-10-01, 2026-10-01)
FWD_YEARS = (2023, 2024, 2025, 2026, 2027)
EPS = 1e-12
BAR_LL, BAR_ECE, SLOPE_LO, SLOPE_HI = 0.0040, 0.025, 0.90, 1.10
SLICES = (("q1", 4.0), ("h1", 2.0))
KINDS = ("q1_margin", "q1_total", "h1_margin", "h1_total")


def log(*a):
    print(*a, flush=True)


def load_v1():
    spec = importlib.util.spec_from_file_location("v1build", V1DIR / "code/build.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / "data").mkdir(exist_ok=True)
    m.ROOT = WORK
    m.PBP_DIR = DATA
    m.TABLES = DATA
    return m


# ------------------------------------------------------------------ frame
def derive_period_scores_all(v1):
    """v1's derive_period_scores with one more PBP season (2027 = 2026-27)."""
    cache = WORK / "data/period_scores_v2.parquet"
    if cache.exists():
        return pd.read_parquet(cache)
    frames = []
    for yr in FWD_YEARS:
        p = DATA / f"play_by_play_{yr}.parquet"
        if not p.exists():
            log(f"missing PBP {yr}: skipped")
            continue
        df = pd.read_parquet(p, columns=["game_id", "period_number", "away_score",
                                         "home_score", "game_date"])
        g = df.groupby("game_id")
        out = pd.DataFrame({"game_date_pbp": g["game_date"].first(),
                            "n_periods": g["period_number"].max()})
        for per, name in ((1, "q1"), (2, "h1"), (3, "q3")):
            sub = df[df.period_number == per]
            m = sub.groupby("game_id").agg(**{f"{name}_home": ("home_score", "max"),
                                              f"{name}_away": ("away_score", "max")})
            out = out.join(m)
        fin = g.agg(final_home=("home_score", "max"), final_away=("away_score", "max"))
        frames.append(out.join(fin).reset_index())
        log(f"PBP {yr}: {df.game_id.nunique()} games")
        del df
    ps = pd.concat(frames, ignore_index=True).drop_duplicates("game_id")
    ps.to_parquet(cache)
    return ps


def build_frame(v1):
    ps = derive_period_scores_all(v1)
    v1.derive_period_scores = lambda: ps  # v1.build_frame calls this global
    df, agree, q3 = v1.build_frame()
    df["set"] = np.where(df.game_date < v1.CUTOFF, "fit",
                         np.where(df.game_date < HOLD_END, "holdout", "forward"))
    return df, agree, q3


# ------------------------------------------------------------ weighted fit
def recency_weights(dates, anchor):
    d = np.abs((pd.to_datetime(dates) - pd.Timestamp(anchor)).dt.days.values.astype(float))
    w = 0.5 ** (d / HALF_LIFE_DAYS)
    return w / w.mean()


def _wls(X, y, w):
    if w is None:
        beta, *_ = np.linalg.lstsq(X, y, rcond=None)
        return beta
    sw = np.sqrt(w)
    beta, *_ = np.linalg.lstsq(X * sw[:, None], y * sw, rcond=None)
    return beta


def fit_slice(v1, d, s, w):
    X = np.column_stack([np.ones(len(d)), d.exp_total.values])
    Xm = np.column_stack([np.ones(len(d)), d.exp_margin.values])
    bt = _wls(X, d[f"{s}_total"].values, w)
    bm = _wls(Xm, d[f"{s}_margin"].values, w)
    res_t = d[f"{s}_total"].values - X @ bt
    res_m = d[f"{s}_margin"].values - Xm @ bm
    ww = np.ones(len(d)) if w is None else w

    def shrunk_adj(values, keys):
        k = pd.Series(keys)
        tmp = pd.DataFrame({"k": k.values, "wv": ww * values, "w": ww})
        agg = tmp.groupby("k").agg(sv=("wv", "sum"), sw=("w", "sum"))
        return (agg.sv / (agg.sw + v1.SHRINK_K)).to_dict()

    adj = {"t_home": shrunk_adj(res_t, d.home_team_id.values),
           "t_away": shrunk_adj(res_t, d.away_team_id.values),
           "m_home": shrunk_adj(res_m, d.home_team_id.values),
           "m_away": shrunk_adj(res_m, d.away_team_id.values)}
    return {"bt": bt, "bm": bm, "adj": adj}


def _cov(a, b=None, w=None):
    if b is None:
        return np.cov(a.T) if w is None else np.cov(a.T, aweights=w)
    return (np.cov(a, b)[0, 1] if w is None else np.cov(a, b, aweights=w)[0, 1])


def residual_cov(v1, d, pars, w):
    res = {}
    for s in ("q1", "q2"):
        mu_m, mu_t = v1.predict_slice(d, s, pars[s])
        res[s] = np.column_stack([d[f"{s}_margin"].values - mu_m,
                                  d[f"{s}_total"].values - mu_t])
    cov = {s: _cov(res[s], w=w) for s in res}
    c = (_cov(res["q1"][:, 0], res["q2"][:, 0], w), _cov(res["q1"][:, 1], res["q2"][:, 1], w),
         _cov(res["q1"][:, 0], res["q2"][:, 1], w), _cov(res["q1"][:, 1], res["q2"][:, 0], w))
    cm = np.array([[c[0], c[2]], [c[3], c[1]]])
    cov["h1"] = cov["q1"] + cov["q2"] + cm + cm.T
    return cov, res


def shift_fit(p, y):
    """1-parameter logit shift (slope fixed at 1) by maximum likelihood."""
    pc = np.clip(p, 1e-9, 1 - 1e-9)
    z = np.log(pc / (1 - pc))

    def nll(a):
        q = np.clip(1 / (1 + np.exp(-(a[0] + z))), EPS, 1 - EPS)
        return -np.sum(y * np.log(q) + (1 - y) * np.log(1 - q))

    r = optimize.minimize(nll, [0.0], method="Nelder-Mead", options={"xatol": 1e-8, "fatol": 1e-10})
    return [float(r.x[0]), 1.0]


def fit_pipeline(v1, df, c1, c2):
    """Everything fit on the fit window only. Returns a model dict."""
    fit = df[df.set == "fit"].copy()
    assert fit.game_date.max() < v1.CUTOFF
    fit_sorted = fit.sort_values("game_date").reset_index(drop=True)
    cutoff = v1.CUTOFF

    def wfor(frame, anchor):
        return recency_weights(frame.game_date, anchor) if c1 else None

    res_fg = np.column_stack([fit.margin.values - fit.exp_margin.values,
                              fit.game_total.values - fit.exp_total.values])
    cov_fg = np.cov(res_fg.T)  # baseline dispersion: unchanged from v1

    blocks = np.array_split(np.arange(len(fit_sorted)), 5)
    oof = {s: {"pm": [], "po": [], "ym": [], "yo": []} for s, _ in SLICES}
    sd_grid = np.round(np.arange(0.80, 1.251, 0.025), 3)
    for b in blocks:
        tr = fit_sorted.drop(index=b)
        te = fit_sorted.loc[b]
        w = wfor(tr, te.game_date.min())
        pars = {s: fit_slice(v1, tr, s, w) for s in ("q1", "q2")}
        covs, res_tr = residual_cov(v1, tr, pars, w)
        fam = {s: v1.choose_family(res_tr[s], covs[s]) for s in ("q1", "q2")}
        dists = {s: v1.Dist(covs[s], fam[s][1], fam[s][2]) for s in ("q1", "q2")}
        mu = {s: v1.predict_slice(te, s, pars[s]) for s in ("q1", "q2")}
        mu["h1"] = (mu["q1"][0] + mu["q2"][0], mu["q1"][1] + mu["q2"][1])
        dists["h1"] = v1.Dist(covs["h1"], fam["q1"][1], fam["q1"][2])
        for s, div in SLICES:
            d = dists[s]
            pm = 1 - d.cdf_m(0.5, mu[s][0])
            line = np.floor(te.exp_total.values / div)
            po = 1 - d.cdf_t(line + 0.5, mu[s][1], 1.05)
            oof[s]["pm"].append(pm)
            oof[s]["ym"].append((te[f"{s}_margin"].values > 0).astype(float))
            oof[s]["po"].append(po)
            oof[s]["yo"].append((te[f"{s}_total"].values > line).astype(float))
    calib = {}
    for s, _ in SLICES:
        pm, ym = np.concatenate(oof[s]["pm"]), np.concatenate(oof[s]["ym"])
        po, yo = np.concatenate(oof[s]["po"]), np.concatenate(oof[s]["yo"])
        over = shift_fit(po, yo) if c2 else v1.platt_fit(po, yo).tolist()
        calib[s] = {"platt_margin": v1.platt_fit(pm, ym).tolist(),
                    "platt_total_over": over,
                    "over_calibration": "logit shift, slope fixed 1" if c2 else "platt 2-param"}

    w_fin = wfor(fit, cutoff)
    pars = {s: fit_slice(v1, fit, s, w_fin) for s in ("q1", "q2")}
    covs, res_fit = residual_cov(v1, fit, pars, w_fin)
    fam = {s: v1.choose_family(res_fit[s], covs[s]) for s in ("q1", "q2")}
    dists = {s: v1.Dist(covs[s], fam[s][1], fam[s][2]) for s in ("q1", "q2")}
    dists["h1"] = v1.Dist(covs["h1"], fam["q1"][1], fam["q1"][2])

    halves = np.array_split(np.arange(len(fit_sorted)), 2)
    chosen = []
    for a, b in ((halves[0], halves[1]), (halves[1], halves[0])):
        tr, te = fit_sorted.loc[a], fit_sorted.loc[b]
        w = wfor(tr, te.game_date.min())
        pp = {s: fit_slice(v1, tr, s, w) for s in ("q1", "q2")}
        cc, rr = residual_cov(v1, tr, pp, w)
        ff = {s: v1.choose_family(rr[s], cc[s]) for s in ("q1", "q2")}
        dd = {s: v1.Dist(cc[s], ff[s][1], ff[s][2]) for s in ("q1", "q2")}
        dd["h1"] = v1.Dist(cc["h1"], ff["q1"][1], ff["q1"][2])
        mm = {s: v1.predict_slice(te, s, pp[s]) for s in ("q1", "q2")}
        mm["h1"] = (mm["q1"][0] + mm["q2"][0], mm["q1"][1] + mm["q2"][1])
        row = {}
        for s, _ in SLICES:
            y = te[f"{s}_total"].values
            nl = []
            for sc in sd_grid:
                p = dd[s].cdf_t(y + 0.5, mm[s][1], sc) - dd[s].cdf_t(y - 0.5, mm[s][1], sc)
                nl.append(-np.sum(np.log(np.clip(p, EPS, 1))))
            row[s] = float(sd_grid[int(np.argmin(nl))])
        chosen.append(row)
    scales = {s: float(np.mean([c[s] for c in chosen])) for s, _ in SLICES}
    ess = None if w_fin is None else float(w_fin.sum() ** 2 / (w_fin ** 2).sum())
    return {"pars": pars, "covs": covs, "fam": fam, "dists": dists, "calib": calib,
            "scales": scales, "cov_fg": cov_fg, "n_fit": int(len(fit)), "ess_fit": ess}


# ----------------------------------------------------------------- grading
def grade(v1, model, frame):
    """Per-game arrays and point metrics on `frame` (holdout or forward)."""
    pars, dists, calib, scales, cov_fg = (model["pars"], model["dists"], model["calib"],
                                          model["scales"], model["cov_fg"])
    mu = {s: v1.predict_slice(frame, s, pars[s]) for s in ("q1", "q2")}
    mu["h1"] = (mu["q1"][0] + mu["q2"][0], mu["q1"][1] + mu["q2"][1])
    out = {}
    for s, div in SLICES:
        d = dists[s]
        cov_b = cov_fg / div
        sd_bm, sd_bt = np.sqrt(cov_b[0, 0]), np.sqrt(cov_b[1, 1])
        mu_m, mu_t = mu[s]
        bm_mu_m = frame.exp_margin.values / div
        bm_mu_t = frame.exp_total.values / div
        ym_raw = frame[f"{s}_margin"].values
        yt = frame[f"{s}_total"].values
        ym = (ym_raw > 0).astype(float)
        pm_raw = 1 - d.cdf_m(0.5, mu_m)
        pm = v1.platt_apply(pm_raw, calib[s]["platt_margin"])
        pb = 1 - stats.norm.cdf((0.5 - bm_mu_m) / sd_bm)
        p_mod = np.clip(d.cdf_t(yt + 0.5, mu_t, scales[s]) - d.cdf_t(yt - 0.5, mu_t, scales[s]), EPS, 1)
        p_bas = np.clip(stats.norm.cdf((yt + 0.5 - bm_mu_t) / sd_bt)
                        - stats.norm.cdf((yt - 0.5 - bm_mu_t) / sd_bt), EPS, 1)
        line = np.floor(bm_mu_t)
        po_raw = 1 - d.cdf_t(line + 0.5, mu_t, scales[s])
        po = v1.platt_apply(po_raw, calib[s]["platt_total_over"])
        po_b = 1 - stats.norm.cdf((line + 0.5 - bm_mu_t) / sd_bt)
        yo = (yt > line).astype(float)
        pmc = np.clip(pm, EPS, 1 - EPS)
        pbc = np.clip(pb, EPS, 1 - EPS)
        ll_m_model = -(ym * np.log(pmc) + (1 - ym) * np.log(1 - pmc))
        ll_m_base = -(ym * np.log(pbc) + (1 - ym) * np.log(1 - pbc))
        out[s] = {
            "pm": pm, "pm_raw": pm_raw, "pb": pb, "ym": ym, "po": po, "po_b": po_b, "yo": yo,
            "ll_m_model": ll_m_model, "ll_m_base": ll_m_base,
            "ll_t_model": -np.log(p_mod), "ll_t_base": -np.log(p_bas),
            "mu_m": mu_m, "mu_t": mu_t, "yt": yt, "ymargin": ym_raw,
            "bm_mu_t": bm_mu_t, "line": line,
            "sd_t": np.sqrt(model["covs"][s][1, 1] if s != "h1" else model["covs"]["h1"][1, 1]) * scales[s],
            "sd_t_unscaled": np.sqrt(d.cov[1, 1]), "family": d.family, "df": d.df,
        }
    return out


def point_metrics(v1, g):
    m = {}
    for s, _ in SLICES:
        a = g[s]
        slope_raw, _ = v1.calib_slope(a["pm_raw"], a["ym"])
        slope_m, _ = v1.calib_slope(a["pm"], a["ym"])
        slope_t, _ = v1.calib_slope(a["po"], a["yo"])
        m[s] = {
            "n": int(len(a["ym"])),
            "margin": {"model_LL": float(a["ll_m_model"].mean()),
                       "baseline_LL": float(a["ll_m_base"].mean()),
                       "improvement": float(a["ll_m_base"].mean() - a["ll_m_model"].mean()),
                       "ECE": v1.ece(a["pm"], a["ym"]), "slope": slope_m,
                       "slope_before_calibration": slope_raw,
                       "bias": float(np.mean(a["pm"] - a["ym"])),
                       "baseline_ECE": v1.ece(a["pb"], a["ym"])},
            "total": {"model_LL": float(a["ll_t_model"].mean()),
                      "baseline_LL": float(a["ll_t_base"].mean()),
                      "improvement": float(a["ll_t_base"].mean() - a["ll_t_model"].mean()),
                      "ECE_over": v1.ece(a["po"], a["yo"]), "slope_over": slope_t,
                      "bias_over": float(np.mean(a["po"] - a["yo"])),
                      "mean_err": float(np.mean(a["mu_t"] - a["yt"])),
                      "baseline_mean_err": float(np.mean(a["bm_mu_t"] - a["yt"]))},
        }
    pooled = {k: float(np.mean([m[s]["margin"][f"{k}_LL"] for s, _ in SLICES]
                               + [m[s]["total"][f"{k}_LL"] for s, _ in SLICES]))
              for k in ("model", "baseline")}
    pooled["improvement"] = pooled["baseline"] - pooled["model"]
    return m, pooled


def game_diffs(g):
    """(n, 4) per-game paired LL differences baseline - model, KINDS order."""
    cols = []
    for s, _ in SLICES:
        cols.append(g[s]["ll_m_base"] - g[s]["ll_m_model"])
        cols.append(g[s]["ll_t_base"] - g[s]["ll_t_model"])
    return np.column_stack(cols)


def bootstrap(v1, g, n_ll=2000, n_cal=500, n_null=1000, seed=20261223):
    """CIs for LL differences (paired), ECE and slope; null ECE under own p."""
    rng = np.random.default_rng(seed)
    n = len(g["q1"]["ym"])
    diffs = game_diffs(g)
    pooled_d = diffs.mean(axis=1)
    bd = np.empty((n_ll, 4))
    bp = np.empty(n_ll)
    for i in range(n_ll):
        idx = rng.integers(0, n, n)
        bd[i] = diffs[idx].mean(axis=0)
        bp[i] = pooled_d[idx].mean()
    ci = lambda x: [float(np.quantile(x, 0.025)), float(np.quantile(x, 0.975))]
    out = {"pooled": {"diff": float(pooled_d.mean()), "SE": float(bp.std()), "CI95": ci(bp)},
           "slices": {k: {"diff": float(diffs[:, j].mean()), "SE": float(bd[:, j].std()),
                          "CI95": ci(bd[:, j])} for j, k in enumerate(KINDS)},
           "cal": {}}
    for s, _ in SLICES:
        a = g[s]
        for surf, p, y in (("margin", a["pm"], a["ym"]), ("total_over", a["po"], a["yo"])):
            e_pt = v1.ece(p, y)
            es, ss = [], []
            for _ in range(n_cal):
                idx = rng.integers(0, n, n)
                es.append(v1.ece(p[idx], y[idx]))
                if len(np.unique(y[idx])) > 1:
                    ss.append(v1.calib_slope(p[idx], y[idx])[0])
            null = []
            for _ in range(n_null):
                yy = (rng.random(n) < p).astype(float)
                null.append(v1.ece(p, yy))
            null = np.array(null)
            out["cal"][f"{s}_{surf}"] = {
                "ECE": e_pt, "ECE_CI95": ci(es),
                "ECE_null_mean": float(null.mean()), "ECE_null_CI95": ci(null),
                "P_ECE_below_bar_if_perfectly_calibrated": float(np.mean(null < BAR_ECE)),
                "slope": v1.calib_slope(p, y)[0], "slope_CI95": ci(ss), "slope_SE": float(np.std(ss)),
            }
    return out


def bars_and_verdict(m, pooled, bs):
    rows = []

    def add(name, val, thr, kind, ci):
        if kind == "ge":
            ok = val >= thr
            decidable = ci[0] >= thr or ci[1] < thr
        elif kind == "lt":
            ok = val < thr
            decidable = ci[1] < thr or ci[0] >= thr
        else:
            ok = thr[0] <= val <= thr[1]
            decidable = (ci[0] >= thr[0] and ci[1] <= thr[1]) or ci[1] < thr[0] or ci[0] > thr[1]
        rows.append({"bar": name, "value": float(val), "threshold": thr, "rule": kind,
                     "CI95": ci, "pass": bool(ok), "decidable": bool(decidable)})

    for s, _ in SLICES:
        for k in ("margin", "total"):
            add(f"{s}_{k}_LL", m[s][k]["improvement"], BAR_LL, "ge", bs["slices"][f"{s}_{k}"]["CI95"])
    for s, _ in SLICES:
        c = bs["cal"]
        add(f"{s}_margin_ECE", m[s]["margin"]["ECE"], BAR_ECE, "lt", c[f"{s}_margin"]["ECE_CI95"])
        add(f"{s}_total_ECE", m[s]["total"]["ECE_over"], BAR_ECE, "lt", c[f"{s}_total_over"]["ECE_CI95"])
    for s, _ in SLICES:
        c = bs["cal"]
        add(f"{s}_margin_slope", m[s]["margin"]["slope"], (SLOPE_LO, SLOPE_HI), "in",
            c[f"{s}_margin"]["slope_CI95"])
        add(f"{s}_total_slope", m[s]["total"]["slope_over"], (SLOPE_LO, SLOPE_HI), "in",
            c[f"{s}_total_over"]["slope_CI95"])
    add("pooled_LL", pooled["improvement"], BAR_LL, "ge", bs["pooled"]["CI95"])
    npass = sum(r["pass"] for r in rows)
    slice_ll = [r for r in rows if r["bar"].endswith("_LL") and r["bar"] != "pooled_LL"]
    any_ll = any(r["pass"] for r in slice_ll)
    verdict = "PASS" if npass == len(rows) else ("PARTIAL" if any_ll else "KILL")
    und = [r["bar"] for r in rows if not r["decidable"]]
    # Can the verdict CLASS flip inside the CIs? (pre-registered rule)
    if verdict == "KILL":
        flippable = any(not r["decidable"] for r in slice_ll)
    elif verdict == "PARTIAL":
        flippable = (all(not r["decidable"] for r in slice_ll if r["pass"])
                     or all(not r["decidable"] for r in rows if not r["pass"]))
    else:
        flippable = any(not r["decidable"] for r in rows if r["pass"])
    headline = verdict
    if flippable:
        headline = f"UNDERPOWERED, no verdict (point verdict {verdict}; verdict class can flip inside the CIs)"
    elif und:
        headline = f"{verdict} (UNDERPOWERED on {len(und)} of {len(rows)} bars)"
    return {"bars": rows, "n_pass": npass, "n_bars": len(rows), "point_verdict": verdict,
            "undecidable": und, "verdict_class_can_flip": bool(flippable),
            "headline": headline}


def run_variant(v1, df, name, c1, c2, do_boot=True):
    log(f"== variant {name} (c1={c1}, c2={c2})")
    model = fit_pipeline(v1, df, c1, c2)
    res = {"name": name, "c1_recency_weight": c1, "c2_over_shift": c2,
           "ess_fit": model["ess_fit"], "n_fit": model["n_fit"],
           "scales": model["scales"],
           "calibration": model["calib"],
           "slice_regressions": {s: {"total_beta": model["pars"][s]["bt"].tolist(),
                                     "margin_beta": model["pars"][s]["bm"].tolist(),
                                     "cov": model["covs"][s].tolist(),
                                     "family": [model["fam"][s][1], model["fam"][s][2]]}
                                 for s in ("q1", "q2")},
           "h1_cov": model["covs"]["h1"].tolist()}
    games = {}
    for label in ("holdout", "forward"):
        fr = df[df.set == label]
        if len(fr) == 0:
            continue
        g = grade(v1, model, fr)
        m, pooled = point_metrics(v1, g)
        entry = {"n": int(len(fr)), "metrics_by_slice": m, "pooled_LL": pooled}
        if do_boot:
            bs = bootstrap(v1, g, n_ll=2000 if label == "holdout" else 1000,
                           n_cal=500 if label == "holdout" else 200,
                           n_null=1000 if label == "holdout" else 300)
            entry["bootstrap"] = bs
            if label == "holdout":
                entry["bars"] = bars_and_verdict(m, pooled, bs)
        res[label] = entry
        games[label] = (fr, g)
        log(f"  {label}: n={len(fr)} pooled impr {pooled['improvement']:+.5f}")
    return res, games, model


def paired_vs(v1ref_g, g, seed=7):
    """Paired LL difference v2 vs v1ref per slice and pooled on same games."""
    rng = np.random.default_rng(seed)
    d_new = game_diffs(g)  # baseline - new
    d_old = game_diffs(v1ref_g)  # baseline - old
    d = d_new - d_old  # old_LL - new_LL, positive = new better
    n = len(d)
    pooled = d.mean(axis=1)
    bp = np.array([pooled[rng.integers(0, n, n)].mean() for _ in range(2000)])
    out = {"pooled": {"diff_new_better": float(pooled.mean()),
                      "CI95": [float(np.quantile(bp, .025)), float(np.quantile(bp, .975))]}}
    for j, k in enumerate(KINDS):
        b = np.array([d[rng.integers(0, n, n), j].mean() for _ in range(1000)])
        out[k] = {"diff_new_better": float(d[:, j].mean()),
                  "CI95": [float(np.quantile(b, .025)), float(np.quantile(b, .975))]}
    return out


def check_v1_reproduction(res_ref):
    old = json.loads((V1DIR / "outputs/metrics.json").read_text())
    worst = 0.0
    for s, _ in SLICES:
        for k, keys in (("margin", ("model_LL", "baseline_LL", "improvement", "ECE", "slope", "bias")),
                        ("total", ("model_LL", "baseline_LL", "improvement", "ECE_over", "slope_over"))):
            for key in keys:
                a = old["metrics_by_slice"][s][k][key]
                b = res_ref["holdout"]["metrics_by_slice"][s][k][key]
                worst = max(worst, abs(a - b))
    worst = max(worst, abs(old["pooled_LL"]["improvement"] - res_ref["holdout"]["pooled_LL"]["improvement"]))
    return worst


def main():
    v1 = load_v1()
    df, agree, q3_rate = build_frame(v1)
    log(f"frame sets: {df.set.value_counts().to_dict()}")
    OUT.mkdir(parents=True, exist_ok=True)
    variants = (("v1ref", False, False), ("v2", True, True),
                ("c1only", True, False), ("c2only", False, True))
    allres, store = {}, {}
    for name, c1, c2 in variants:
        r, games, model = run_variant(v1, df, name, c1, c2)
        allres[name] = r
        store[name] = (games, model)
        if name == "v1ref":
            worst = check_v1_reproduction(r)
            log(f"v1ref vs committed v1 metrics: max abs diff {worst:.2e}")
            assert worst < 1e-9, "v1 reference does not reproduce committed v1 metrics"
            allres[name]["reproduces_v1_max_abs_diff"] = worst
    for name in ("v2", "c1only", "c2only"):
        for label in ("holdout", "forward"):
            if label in store[name][0] and label in store["v1ref"][0]:
                allres[name][label]["paired_vs_v1ref"] = paired_vs(store["v1ref"][0][label][1],
                                                                    store[name][0][label][1])
    allres["_meta"] = {
        "lane": "MOD-PER-v2 NBA sub-period lines (refit of MOD-13)",
        "status": "UNVALIDATED, shadow-grade; no edge claimed",
        "fit_window": f"games before 2024-10-01: {int((df.set=='fit').sum())}",
        "holdout": f"games 2024-10-01 .. 2026-09-30: {int((df.set=='holdout').sum())}",
        "forward_unseen_by_v1": f"games on/after 2026-10-01: {int((df.set=='forward').sum())}",
        "pbp_team_game_final_agreement_rate": agree, "pbp_team_game_q3_agreement_rate": q3_rate,
        "half_life_days": HALF_LIFE_DAYS, "peak_rss_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6,
        "verdict_variant": "v2",
    }
    (OUT / "metrics.json").write_text(json.dumps(allres, indent=1, default=float))
    # graded rows for the verdict variant (holdout + forward), for the witness
    rows = []
    games, model = store["v2"]
    g1 = store["v1ref"][0]
    for label, (fr, g) in games.items():
        for s, _ in SLICES:
            a = g[s]
            rows.append(pd.DataFrame({
                "set": label, "game_id": fr.game_id.values, "game_date": fr.game_date.values,
                "slice": s, "slice_margin": a["ymargin"], "slice_total": a["yt"],
                "model_mu_margin": a["mu_m"], "model_mu_total": a["mu_t"],
                "model_sd_total": a["sd_t"], "family": a["family"], "df": a["df"] if a["df"] else 0,
                "v1ref_mu_margin": g1[label][1][s]["mu_m"], "v1ref_mu_total": g1[label][1][s]["mu_t"],
                "v1ref_sd_total": g1[label][1][s]["sd_t"],
                "p_margin_win": a["pm"], "p_over": a["po"], "over_line": a["line"],
            }))
    pd.concat(rows).to_parquet(WORK / "graded_rows_v2.parquet")
    pd.concat(rows).to_parquet(OUT / "graded_rows_v2.parquet")
    log("wrote metrics.json")
    return allres


if __name__ == "__main__":
    main()
