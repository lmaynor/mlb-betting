"""NBA-05 forward analysis: forms A/B on the banked Oct 21 - Nov 15, 2026 accumulator window.
Full PRD-04 Tier-1 gate incl. the fail-closed sharp check (Novig/ProphetX/Pinnacle present in
the panel). CLV = production price-ratio form vs the last pre-tip snapshot at the decision line.
Outputs work_fwd/fwd_results.json + scored_fwd.parquet."""
import os, sys, json
sys.path.insert(0, "/home/hatch/workspace/beezy/nba05-work")
from types import SimpleNamespace
import numpy as np
import pandas as pd
from common import ece, ll, paired_dll, roi_stats, gate, blend_vec
from ev import daily_projections as DP
from mlb_core.odds.utils import american_to_decimal, clv_pct_from_prices
from nba.props import engine_eval as EE

OFFSHORE = {"bovada", "betfair", "pinnacle", "betonline", "betonlineag", "mybookie",
            "bookmakereu", "heritagesports", "lowvig", "betanysports", "sportsbetting",
            "betus", "matchbook"}
B = "/home/hatch/workspace/beezy/nba05-work"
W = f"{B}/work_fwd"
d = pd.read_parquet(f"{W}/priced.parquet")
decay = json.load(open(f"{W}/decay_fit.json"))

def best_of(quotes, side):
    cand = [(american_to_decimal(q["over_am" if side == "over" else "under_am"]), q["book"],
             q["over_am" if side == "over" else "under_am"]) for q in quotes if q["book"] not in OFFSHORE]
    if not cand:
        return None
    dc, bk, am = max(cand)
    return (bk, dc, int(am))

def med_price(quotes, side):
    vals = sorted(american_to_decimal(q["over_am" if side == "over" else "under_am"]) for q in quotes)
    n = len(vals)
    return vals[n // 2] if n % 2 == 1 else 0.5 * (vals[n // 2 - 1] + vals[n // 2])

rows = []
for r in d.itertuples(index=False):
    qs = json.loads(r.book_quotes)
    bo, bu = best_of(qs, "over"), best_of(qs, "under")
    if bo is None or bu is None:
        continue
    side = "over" if r.p_model >= r.p_mkt else "under"
    best = {"over": bo, "under": bu}
    cons = SimpleNamespace(book_quotes=[(q["book"], q["over_am"], q["under_am"], q["fair"]) for q in qs])
    sharp = DP.prd04_consensus_fields(cons, side, best)
    cq = json.loads(r.close_quotes) if isinstance(r.close_quotes, str) else []
    cbo = best_of(cq, "over") if cq else None
    cbu = best_of(cq, "under") if cq else None
    rows.append({
        "player": r.player, "stat": r.stat, "line": float(r.line), "n_books": int(r.n_books),
        "p_model": float(r.p_model), "p_mkt": float(r.p_mkt), "y": float(r.over),
        "date_str": r.game_date_utc, "event_id": r.event_id,
        "best_over": bo, "best_under": bu,
        "med_dec_o": med_price(qs, "over"), "med_dec_u": med_price(qs, "under"),
        "p_sharp_ref_over": sharp["p_sharp_ref_over"], "sharp_ref_book": sharp["p_sharp_ref_book"],
        "game_key": r.event_id, "commence": str(r.commence),
        "mins_to_start": float((pd.Timestamp(r.commence) - pd.Timestamp(r.dec_ts)).total_seconds() / 60.0),
        "close_mins_before_tip": float((pd.Timestamp(r.commence) - pd.Timestamp(r.close_ts)).total_seconds() / 60.0),
        "close_best_over": cbo, "close_best_under": cbu,
        "close_fair": float(np.median([q["fair"] for q in cq])) if cq else None,
        "novig_dec_am": next((q["over_am"] for q in qs if q["book"] == "novig"), None),
        "novig_dec_um": next((q["under_am"] for q in qs if q["book"] == "novig"), None),
        "novig_close_am": next((q["over_am"] for q in cq if q["book"] == "novig"), None),
        "novig_close_um": next((q["under_am"] for q in cq if q["book"] == "novig"), None),
    })
g = pd.DataFrame(rows)
print("forward analysis frame:", len(g), "| sharp ref present:", int(g.p_sharp_ref_over.notna().sum()), flush=True)

g["side_over"] = g.p_model >= g.p_mkt
g["p_blend_A"] = np.nan
for stat in ("points", "rebounds", "threes"):
    m = g.stat == stat
    g.loc[m, "p_blend_A"] = blend_vec(g.loc[m, "p_model"].to_numpy(), g.loc[m, "p_mkt"].to_numpy(),
                                      0.0, 1.0, DP.blend_c("nba", stat), clamp=False)
    prm = decay[stat]
    g.loc[m, "p_blend_B"] = blend_vec(g.loc[m, "p_model"].to_numpy(), g.loc[m, "p_mkt"].to_numpy(),
                                      prm["a"], prm["b"], prm["c"], clamp=True)
cols = ["player", "stat", "line", "n_books", "p_model", "p_mkt", "best_over", "best_under",
        "game_key", "commence", "mins_to_start", "p_sharp_ref_over"]
for form in ("A", "B"):
    passed, reasons = gate(g[cols], g[f"p_blend_{form}"].to_numpy(), "full")
    g[f"sel_{form}"] = passed
    g[f"reasons_{form}"] = [json.dumps(x) for x in reasons]
    print("form", form, "selections:", int(passed.sum()), flush=True)

def clv_block(s):
    out = {"n_sel": int(len(s))}
    ent, dts, fairs, nov = [], [], [], []
    for r in s.itertuples(index=False):
        side = "over" if r.side_over else "under"
        entry = r.best_over if side == "over" else r.best_under
        close = r.close_best_over if side == "over" else r.close_best_under
        if entry is not None and close is not None:
            ent.append(clv_pct_from_prices(entry[2], close[2])); dts.append(r.date_str)
        if r.close_fair is not None and not (isinstance(r.close_fair, float) and np.isnan(r.close_fair)):
            f_dec = r.p_mkt if side == "over" else 1 - r.p_mkt
            f_cls = r.close_fair if side == "over" else 1 - r.close_fair
            fairs.append((f_cls - f_dec) * 100.0)
        na = r.novig_dec_am if side == "over" else r.novig_dec_um
        nc = r.novig_close_am if side == "over" else r.novig_close_um
        if na is not None and nc is not None:
            nov.append(clv_pct_from_prices(na, nc))
    if ent:
        arr = pd.Series(ent, dtype=float)
        se = EE._cluster_se(arr, pd.Series(dts).reset_index(drop=True))
        out["clv"] = {"n": int(len(arr)), "mean_pct": float(arr.mean()), "se": float(se),
                      "t": float(arr.mean() / se) if se and se > 0 else None}
    if fairs:
        out["clv_fair_pp"] = {"n": len(fairs), "mean_pp": float(np.mean(fairs))}
    if nov:
        out["clv_novig"] = {"n": len(nov), "mean_pct": float(np.mean(nov))}
    if len(s):
        out["close_staleness_min"] = {"median": float(s.close_mins_before_tip.median()),
                                      "p75": float(s.close_mins_before_tip.quantile(0.75))}
    return out

def metrics(df, blend_col, sel_col):
    out = {"n_priced": int(len(df))}
    out["ll_blend"] = ll(df["y"], df[blend_col]); out["ll_mkt"] = ll(df["y"], df["p_mkt"])
    m_, se_ = paired_dll(df["y"], df[blend_col], df["p_mkt"], df["date_str"])
    out["dll_blend_minus_mkt"] = m_; out["dll_se"] = se_
    out["ece_blend"] = ece(df["y"], df[blend_col]); out["ece_mkt"] = ece(df["y"], df["p_mkt"])
    s = df[df[sel_col]]
    out["n_selected"] = int(len(s)); out["sel_rate"] = float(len(s) / max(len(df), 1))
    win = (s["y"].to_numpy() == 1.0) == s["side_over"].to_numpy()
    dec_b = np.where(s.side_over, [b[1] for b in s.best_over], [b[1] for b in s.best_under]).astype(float)
    dec_m = np.where(s.side_over, s.med_dec_o, s.med_dec_u).astype(float)
    out["roi_best"] = roi_stats(np.where(win, dec_b - 1, -1.0), s["date_str"])
    out["roi_median"] = roi_stats(np.where(win, dec_m - 1, -1.0), s["date_str"])
    out.update(clv_block(s))
    return out

results = {"window": {"days": int(g.date_str.nunique()), "from": g.date_str.min(), "to": g.date_str.max()},
           "decay_fit_used": decay, "markets": {}}
for stat in ("points", "rebounds", "threes"):
    results["markets"][stat] = {f: metrics(g[g.stat == stat], f"p_blend_{f}", f"sel_{f}") for f in ("A", "B")}
results["pooled"] = {f: metrics(g, f"p_blend_{f}", f"sel_{f}") for f in ("A", "B")}
json.dump(results, open(f"{W}/fwd_results.json", "w"), indent=1, default=float)
g_save = g.copy()
for c in ("best_over", "best_under", "close_best_over", "close_best_under"):
    g_save[c] = [str(x) for x in g[c]]
g_save.to_parquet(f"{W}/scored_fwd.parquet", index=False)
print("FWD DONE")
for stat, mm in results["markets"].items():
    for f in ("A", "B"):
        x = mm[f]
        print(stat, f, "n_priced", x["n_priced"], "n_sel", x["n_selected"], "clv", x.get("clv"),
              "roi_best", x["roi_best"]["roi"], "roi_med", x["roi_median"]["roi"], flush=True)
