"""First-pass SOG replication: their frozen model (lines.csv p_v2/mu) vs beezy's
BettingPros multi-book archive, 2025-26 test window (2025-10-15..2026-04-16).
Benchmark substitution: BP median de-vigged consensus (>=3 two-sided real books)
replaces Pinnacle pick-time/close (BP carries no Pinnacle). Labelled first pass.
"""
import glob, re, unicodedata, json
import numpy as np, pandas as pd
from scipy import stats
from sklearn.linear_model import LogisticRegression

def norm(s):
    if not isinstance(s, str): return ""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z0-9 ]", " ", s.lower())
    return re.sub(r"\s+", " ", s).strip()

def am_prob(o):
    o = float(o)
    return (-o)/((-o)+100) if o < 0 else 100/(o+100)
def am_profit(o):  # profit on 1u stake at american odds
    o = float(o)
    return 100/(-o) if o < 0 else o/100

# ---- their frozen model lines ----
J = pd.read_csv("/home/hatch/workspace/beezy/sog-work/repo/data/shots2/lines.csv")
J["date"] = J["date"].astype(str)
# ambiguity guard: same (date, key) mapping to >1 playerId -> drop
amb = J.groupby(["date","key"])["playerId"].nunique()
bad = amb[amb>1].index
J = J[~J.set_index(["date","key"]).index.isin(bad)].copy()
print("their lines after ambiguity drop:", len(J))

# ---- BP archive ----
files = sorted(glob.glob("/home/hatch/workspace/beezy/sog-work/bp/*.parquet"))
frames = []
for f in files:
    d = pd.read_parquet(f, columns=["date","event_id","player","player_id","team","line","side","book","book_kind","odds","is_main","scheduled"])
    frames.append(d)
bp = pd.concat(frames, ignore_index=True)
bp["date"] = bp["date"].astype(str)
bp = bp[(bp["date"] >= "2025-10-15") & (bp["date"] <= "2026-04-16")]
bp = bp[bp["book_kind"].isin(["book","exchange"])]
bp = bp[bp["is_main"] == True]  # noqa: E712  main line only, like the repo loader
bp["p_imp"] = bp["odds"].map(am_prob)
bp["key"] = bp["player"].map(norm)
print("BP rows (real books, main):", len(bp), "books:", sorted(bp['book'].unique()))

# pair over/under per book -> de-vigged fair
pv = bp.pivot_table(index=["date","event_id","key","player_id","line","book"], columns="side", values="p_imp", aggfunc="first").dropna().reset_index()
pv["fair_over"] = pv["over"]/(pv["over"]+pv["under"])
print("paired book quotes:", len(pv))

cons = pv.groupby(["date","key","line"]).agg(
    cons_fair=("fair_over","median"), n_books=("book","nunique")).reset_index()
cons = cons[cons["n_books"] >= 3]
print("consensus props (>=3 books):", len(cons))

# best prices per side
bp2 = bp.copy()
best = bp2.sort_values("odds", ascending=False)  # higher american = better price? NO: for american, higher value = better payout
# american odds: +200 better than +100 better than -110 better than -150 -> numeric max is best for bettor
best_over = bp2[bp2["side"]=="over"].sort_values("odds", ascending=False).drop_duplicates(["date","key","line"])
best_under = bp2[bp2["side"]=="under"].sort_values("odds", ascending=False).drop_duplicates(["date","key","line"])
best_df = pd.DataFrame({
    "date": best_over["date"].values, "key": best_over["key"].values, "line": best_over["line"].values,
    "best_over_odds": best_over["odds"].values, "best_over_book": best_over["book"].values})
bu = best_under[["date","key","line","odds","book"]].rename(columns={"odds":"best_under_odds","book":"best_under_book"})
best_df = best_df.merge(bu, on=["date","key","line"], how="inner")

# ---- join ----
M = cons.merge(J[["date","key","line","mu","p_v2","shots","y"]], on=["date","key","line"], how="inner")
M = M.merge(best_df, on=["date","key","line"], how="left")
M = M[M["shots"] != M["line"]]  # drop pushes on integer lines (rare)
print("MATCHED props:", len(M), " dates:", M['date'].nunique())

def ll(p,y):
    p=np.clip(p,1e-4,1-1e-4); return float(-np.mean(y*np.log(p)+(1-y)*np.log(1-p)))
def brier(p,y): return float(np.mean((np.asarray(p)-np.asarray(y))**2))

y = M["y"].to_numpy()
print("\n== HEADLINE (matched subset, BP consensus benchmark) ==")
print(f"n={len(M)}  model LL {ll(M['p_v2'],y):.4f} Brier {brier(M['p_v2'],y):.4f}")
print(f"      consensus LL {ll(M['cons_fair'],y):.4f} Brier {brier(M['cons_fair'],y):.4f}")
print(f"LL gain (cons - model): {ll(M['cons_fair'],y)-ll(M['p_v2'],y):+.4f}")

# encompassing
def logit(p):
    p=np.clip(p,1e-4,1-1e-4); return np.log(p/(1-p))
def enc_fit(df):
    X=np.column_stack([logit(df["cons_fair"]), logit(df["p_v2"])])
    lr=LogisticRegression(C=1e6, max_iter=1000).fit(X, df["y"])
    return lr.coef_[0]
a,b = enc_fit(M)
print(f"encompassing: a(consensus)={a:.3f}  b(model)={b:.3f}")
rng=np.random.default_rng(7)
days=M["date"].unique(); by={d:g for d,g in M.groupby("date")}
bs=[]
for _ in range(200):
    pick=rng.choice(days, len(days))
    samp=pd.concat([by[d] for d in pick])
    try: bs.append(enc_fit(samp)[1])
    except Exception: pass
lo,hi=np.percentile(bs,[2.5,97.5])
print(f"b day-cluster bootstrap 95% CI: [{lo:.3f}, {hi:.3f}]  (reps {len(bs)})")

# their frozen blend weights, transferred: a_pin=0.357, b=0.651, c=0.0201 with consensus in the Pinnacle slot
def blend_frozen(df):
    z = 0.3570701741959997*logit(df["cons_fair"]) + 0.6514121614466959*logit(df["p_v2"]) + 0.020093796398168412
    return 1/(1+np.exp(-z))
M["p_blend_frozen"] = blend_frozen(M)
print(f"frozen-blend (transferred) LL {ll(M['p_blend_frozen'],y):.4f}")

# refit blend Oct-Dec, test Jan-Apr (their protocol)
early = M[M["date"] < "2026-01-01"]; late = M[M["date"] >= "2026-01-01"]
Xe=np.column_stack([logit(early["cons_fair"]), logit(early["p_v2"])])
lr=LogisticRegression(C=1e6, max_iter=1000).fit(Xe, early["y"])
Xl=np.column_stack([logit(late["cons_fair"]), logit(late["p_v2"])])
late_blend = lr.predict_proba(Xl)[:,1]
print(f"\nrefit blend coefs: a={lr.coef_[0][0]:.3f} b={lr.coef_[0][1]:.3f} c={lr.intercept_[0]:.3f}")
print(f"Jan-Apr subset n={len(late)}: model LL {ll(late['p_v2'],late['y']):.4f} | consensus LL {ll(late['cons_fair'],late['y']):.4f} | blend LL {ll(late_blend,late['y']):.4f}")

# monthly LL gain
M["month"]=M["date"].str[:7]
print("\nmonthly: n, model LL, consensus LL, gain")
for mo,g in M.groupby("month"):
    print(f"  {mo}: {len(g):5d}  {ll(g['p_v2'],g['y']):.4f}  {ll(g['cons_fair'],g['y']):.4f}  {ll(g['cons_fair'],g['y'])-ll(g['p_v2'],g['y']):+.4f}")

# ---- SOFT LAYER ----
S = M.dropna(subset=["best_over_odds","best_under_odds"]).copy()
S["p_blend"] = S["p_blend_frozen"]
S["fair_over_b"] = S["p_blend"]; S["fair_under_b"] = 1-S["p_blend"]
S["imp_over"] = S["best_over_odds"].map(am_prob); S["imp_under"] = S["best_under_odds"].map(am_prob)
S["gap_over"] = S["fair_over_b"] - S["imp_over"]; S["gap_under"] = S["fair_under_b"] - S["imp_under"]
S["gap_max"] = S[["gap_over","gap_under"]].max(axis=1)
print(f"\n== SOFT LAYER (n={len(S)} matched props with best prices) ==")
print("gap_max quantiles:", {q: round(float(S['gap_max'].quantile(q)),4) for q in [0.5,0.75,0.9,0.95,0.99]})
for gate in [0.0, 0.02, 0.03, 0.05]:
    sel = S[(S["gap_max"]>=gate)]
    print(f"  gate >= {gate:.0%}: {len(sel)} props ({len(sel)/len(S):.1%} would-be-officials rate)")
def roi_at_gate(df, gate, cap=None):
    d=df.copy()
    d["side_over"] = d["gap_over"]>=d["gap_under"]
    d["gap"] = np.where(d["side_over"], d["gap_over"], d["gap_under"])
    d = d[d["gap"]>=gate]
    if cap is not None: d = d[d["gap"]<=cap]
    if len(d)==0: return (0, float('nan'), float('nan'))
    odds = np.where(d["side_over"], d["best_over_odds"], d["best_under_odds"])
    win = np.where(d["side_over"], d["y"], 1-d["y"])
    profit = np.where(win==1, [am_profit(o) for o in odds], -1.0)
    return (len(d), float(np.mean(profit)), float(win.mean()))
for label, gate, cap in [("blend fair, gap>=3pp",0.03,None),("blend fair, 3pp<=gap<=12pp",0.03,0.12),("blend fair, gap>=5pp",0.05,None)]:
    n,r,w = roi_at_gate(S, gate, cap)
    print(f"  {label}: n={n} ROI={r:+.3f} winrate={w:.3f}")
# pure model gate for comparison
S2=S.copy(); S2["fair_over_b"]=S2["p_v2"]; S2["fair_under_b"]=1-S2["p_v2"]
S2["gap_over"]=S2["fair_over_b"]-S2["imp_over"]; S2["gap_under"]=S2["fair_under_b"]-S2["imp_under"]
n,r,w = roi_at_gate(S2, 0.03, 0.12)
print(f"  pure model, 3pp<=gap<=12pp: n={n} ROI={r:+.3f} winrate={w:.3f}")
# no-skill reference: bet both sides at best prices on the same gated props is not meaningful; blind best-price over/under ROI:
for side in ["over","under"]:
    odds = S[f"best_{side}_odds"]; win = S["y"] if side=="over" else 1-S["y"]
    profit = np.where(win==1, [am_profit(o) for o in odds], -1.0)
    print(f"  blind {side} at best price: ROI={np.mean(profit):+.3f} n={len(S)}")
# per-book softness: book fair LL + mean |book fair - consensus|
pv2 = pv.merge(cons[["date","key","line","cons_fair"]], on=["date","key","line"], how="inner")
pv2 = pv2.merge(J[["date","key","line","y"]].drop_duplicates(), on=["date","key","line"], how="inner")
print("\nper-book (props in >=3-book consensus set): book, n, book LL, cons LL on same, mean(book_fair-cons_fair)")
for bk,g in pv2.groupby("book"):
    if len(g)<200: continue
    print(f"  {bk:12s} {len(g):5d}  {ll(g['fair_over'],g['y']):.4f}  {ll(g['cons_fair'],g['y']):.4f}  {np.mean(g['fair_over']-g['cons_fair']):+.4f}")
M.to_csv("/home/hatch/workspace/beezy/sog-work/firstpass_matched.csv", index=False)
print("\nsaved matched frame:", len(M))
