"""NBA-05 diagnostics: (1) Nov-1 study-rule replication on the historical frame (validation);
(2) forward gate-kill decomposition; (3) quote-age of historical gate selections;
(4) ungated + study-rule forward ROI. Output: diag.json + prints."""
import sys, json, ast
sys.path.insert(0, "/home/hatch/workspace/beezy/nba05-work")
import numpy as np
import pandas as pd
from common import roi_stats, blend_vec

B = "/home/hatch/workspace/beezy/nba05-work"
out = {}

def study_rule(df, p_blend, thr, dec_o, dec_u, dates):
    """scripts/nba_engine_vs_market.bets(): side whose prob beats its price's raw implied by >= thr."""
    p = np.asarray(p_blend, dtype=float)
    io, iu = 1.0 / np.asarray(dec_o, dtype=float), 1.0 / np.asarray(dec_u, dtype=float)
    y = df["y"].to_numpy(dtype=float) if "y" in df else df["over"].to_numpy(dtype=float)
    e_over, e_under = p - io, (1.0 - p) - iu
    take_over = e_over >= e_under
    edge = np.where(take_over, e_over, e_under)
    sel = edge >= thr
    win = np.where(take_over, y == 1.0, y == 0.0)
    dec_side = np.where(take_over, np.asarray(dec_o, dtype=float), np.asarray(dec_u, dtype=float))
    prof = np.where(win, dec_side - 1.0, -1.0)
    return sel, prof, np.asarray(dates).astype(str)

# ---------- (1) historical study-rule replication with plain walk-forward refit blends
H = pd.read_parquet(f"{B}/work_hist/scored_hist.parquet")
fits = json.load(open(f"{B}/work_hist/hist_results.json"))["fits"]
H["p_blend_plainwf"] = np.nan
for stat in ("points", "rebounds", "threes"):
    for S in ("2022", "2023", "2024", "2025"):
        m = (H.stat == stat) & (H.season == int(S))
        prm = fits[stat][S]["plain"]
        H.loc[m, "p_blend_plainwf"] = blend_vec(H.loc[m, "p_model"], H.loc[m, "p_mkt"],
                                                prm["a"], prm["b"], prm["c"], clamp=True)
rep = {}
for stat in ("points", "rebounds", "threes", "pooled"):
    d = H if stat == "pooled" else H[H.stat == stat]
    rep[stat] = {}
    for px, (co, cu) in (("median", ("dec_med_o", "dec_med_u")), ("best", ("dec_best_o", "dec_best_u"))):
        sel, prof, dts = study_rule(d, d.p_blend_plainwf, 0.03, d[co], d[cu], d.date_str)
        rep[stat][px] = roi_stats(prof[sel], dts[sel])
    per = {}
    for S in (2022, 2023, 2024, 2025):
        ds = d[d.season == S]
        sel, prof, dts = study_rule(ds, ds.p_blend_plainwf, 0.03, ds.dec_med_o, ds.dec_med_u, ds.date_str)
        if sel.sum():
            per[str(S)] = roi_stats(prof[sel], dts[sel], 300)
    rep[stat]["per_season_median"] = per
out["study_rule_hist_thr3"] = rep
for stat, r in rep.items():
    print("STUDY-RULE hist", stat, "median:", r["median"], "| best:", r["best"], flush=True)

# ---------- (2) forward gate-kill decomposition
F = pd.read_parquet(f"{B}/work_fwd/scored_fwd.parquet")
from collections import Counter
for form in ("A", "B"):
    reasons = [json.loads(x) for x in F[f"reasons_{form}"]]
    allc = Counter(x for rs in reasons for x in rs)
    only = Counter(rs[0] for rs in reasons if len(rs) == 1)
    out[f"fwd_reasons_{form}"] = {"any": dict(allc), "sole_reason": dict(only),
                                 "n_rows": len(reasons), "n_pass": int(sum(1 for rs in reasons if not rs))}
    print("FWD reasons", form, "pass", out[f"fwd_reasons_{form}"]["n_pass"], "| any:", allc.most_common(), flush=True)

# ---------- (3) quote age of historical gate selections (stale-quote test)
ex = pd.concat([pd.read_parquet(f"{B}/work_hist/extras_{s}.parquet") for s in ("pts", "reb", "threes")])
age = ex[["event_id", "player_id", "stat", "line", "age_best_o", "age_best_u"]].copy()
age["stat"] = age["stat"].map({"pts": "points", "reb": "rebounds", "threes": "threes"})
Hm = H.merge(age, on=["event_id", "player_id", "stat", "line"], how="left")
Hm["age_side"] = np.where(Hm.side_over, Hm.age_best_o, Hm.age_best_u)
age_stats = {}
for form in ("A", "B"):
    s = Hm[Hm[f"sel_{form}"]]
    age_stats[form] = {"n": int(len(s)), "median_age_min": float(s.age_side.median()) if len(s) else None,
                       "share_age_gt_60min": float((s.age_side > 60).mean()) if len(s) else None}
allrows = Hm[Hm.season >= 2022]
age_stats["all_priced"] = {"median_age_min": float(allrows.age_side.median()),
                           "share_age_gt_60min": float((allrows.age_side > 60).mean())}
out["quote_age"] = age_stats
print("QUOTE AGE:", age_stats, flush=True)

# ---------- (4) forward ungated + study-rule ROI
def tup_dec(s, idx):
    return float(ast.literal_eval(s)[1])
F["dec_best_o"] = [tup_dec(x, 1) for x in F.best_over]
F["dec_best_u"] = [tup_dec(x, 1) for x in F.best_under]
F["y"] = F["y"].astype(float)
ung, sr = {}, {}
for stat in ("points", "rebounds", "threes", "pooled"):
    d = F if stat == "pooled" else F[F.stat == stat]
    win = (d.y.to_numpy() == 1.0) == d.side_over.to_numpy()
    for nm, (co, cu) in (("best", ("dec_best_o", "dec_best_u")), ("median", ("med_dec_o", "med_dec_u"))):
        dec_side = np.where(d.side_over, d[co], d[cu]).astype(float)
        ung.setdefault(stat, {})[nm] = roi_stats(np.where(win, dec_side - 1, -1.0), d.date_str)
    sel, prof, dts = study_rule(d, d.p_blend_A, 0.03, d.dec_best_o, d.dec_best_u, d.date_str)
    sr[stat] = {"best_thr3_A": roi_stats(prof[sel], dts[sel])}
    selm, profm, dtsm = study_rule(d, d.p_blend_A, 0.03, d.med_dec_o, d.med_dec_u, d.date_str)
    sr[stat]["median_thr3_A"] = roi_stats(profm[selm], dtsm[selm])
out["fwd_ungated_model_side"] = ung
out["fwd_study_rule"] = sr
for stat in ung:
    print("FWD ungated", stat, ung[stat], "| study-rule A:", sr[stat], flush=True)

json.dump(out, open(f"{B}/diag.json", "w"), indent=1, default=float)
print("DIAG DONE")
