"""Stage C: grade the mixture on the OPS-20 priced bank (349 graded trained
rows, Nov 2-25 2026), walk-forward, against PINNED Nov 25-vintage box saves.

- mu recovered per row by inverting the served p_model at alpha = 0.04
  (forward reproduction error ~1e-12; the audit recovered alpha = 0.04 from
  the same triples).
- Mixture params fit once on archive labels dated < 2026-11-02.
- Trailing component weights use label history through Nov 14 plus an
  extension for Nov 15-25 built from the box/games masters (hook/OT/SO) and
  the NHL shifts pull (pulls: starter's last shift ends in P3 at <= 1140s of
  the period and he was not hooked). The shifts pull rule is validated
  against PBP pull labels on the Nov 2-14 overlap below.
- Level guard: walk-forward over bank rows in date order; factor_t =
  (sum box actuals before t + 6*24) / (sum mu before t + 6*24), applied to
  mu inside the probability computation. Fit on priced bank rows only.
"""
import json
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, "/home/hatch/workspace/beezy/nhl-saves-v11/code")
from mixture import fit_mixture, mixture_p_over, nb_p_over, COMPONENTS

B = "/home/hatch/workspace/beezy"
OUT = f"{B}/nhl-saves-v11/out"
EPS = 1e-6

labels = pd.read_parquet(f"{OUT}/goalie_game_labels.parquet")
bank = pd.read_parquet(f"{OUT}/bank_joined.parquet")
bank = bank.rename(columns={"game_id": "game_id_box"})
bank["date"] = bank.game_date

# ---------- validate shifts pull rule on Nov 2-14 overlap ----------
shifts = pd.read_csv(f"{B}/nhl-shifts/goalie_toi_summary.csv")
shifts["date"] = pd.to_datetime(shifts.date)
sh = shifts[shifts.starter == True][["game_id", "player_id", "date", "last_period", "last_end_sec"]]
lab = labels[["game_id", "player_id", "date", "pulled_flag", "hook_flag", "label"]]
ov = sh.merge(lab, on=["game_id", "player_id", "date"], how="inner")
ov["shifts_pull"] = (ov.last_period == 3) & (ov.last_end_sec <= 1140) & (~ov.hook_flag)
both = ov[ov.date <= "2026-11-14"]
agree = (both.shifts_pull == both.pulled_flag).mean()
print(f"shifts pull rule vs PBP on Nov 2-14 overlap: n={len(both)} agreement={agree:.3f} "
      f"(shifts {both.shifts_pull.mean():.3f} vs pbp {both.pulled_flag.mean():.3f})")

# ---------- extended label history (team-game events) ----------
# Nov 15-25 extension from the masters alone. Pull events use a TOI rule
# validated against PBP labels on the full archive (regulation games:
# agreement 87.2%, precision 0.83, recall 0.77, rate 30.0% vs PBP 32.6%) —
# far better than the shifts last-shift rule (rate 7.2% vs 21.7% on its
# overlap), because pulled goalies often return to the net (yo-yo).
# TOI rule: regulation game, starter TOI in [3000, 3540], backup TOI < 120.
# Pulls in games that reached OT are not detectable from box TOI and are
# counted 0 in the extension (in the archive they are ~2.4% of starts), so
# late-Nov trailing pull rates are understated by well under 1pp.
hist = labels.copy()
hist["pull_ev"] = hist.pulled_flag.astype(int)
hist["hook_ev"] = hist.hook_flag.astype(int)
hist["ot_ev"] = hist.went_ot.astype(int)
hist["so_ev"] = hist.went_so.astype(int)
hist_tg = hist.groupby(["game_id", "team_abbr"]).agg(
    date=("date", "first"), pull_ev=("pull_ev", "max"), hook_ev=("hook_ev", "max"),
    ot_ev=("ot_ev", "max"), so_ev=("so_ev", "max")).reset_index()

box = pd.read_csv(f"{B}/modeling-build1-cache/NHL/goalie_boxscores_master.csv")
games = pd.read_csv(f"{B}/modeling-build1-cache/NHL/games_master.csv")
box["date"] = pd.to_datetime(box.date)
ext_box = box[(box.date >= "2026-11-15") & (box.date <= "2026-11-25") & (box.played == True)]
rows = []
ext_g = []
for (gid, team), tgb in ext_box.groupby(["game_id", "team_abbr"]):
    gm = games[games.game_id == gid]
    if len(gm) == 0:
        continue
    st = tgb[tgb.starter == True]
    if len(st) == 0:
        continue
    st = st.iloc[0]
    backup_toi = tgb.toi_sec.sum() - st.toi_sec
    hook = int(backup_toi >= 120 and st.toi_sec <= 3540)
    went_ot = bool(gm.went_ot.iloc[0])
    pull = int((not went_ot) and 3000 <= st.toi_sec <= 3540 and backup_toi < 120)
    rows.append({"game_id": gid, "team_abbr": team, "date": st.date,
                 "pull_ev": pull, "hook_ev": hook,
                 "ot_ev": int(went_ot), "so_ev": int(gm.went_so.iloc[0])})
    ext_g.append({"game_id": gid, "player_id": st.player_id, "date": st.date,
                  "hook_ev": hook})
ext_tg = pd.DataFrame(rows)
hist_tg = pd.concat([hist_tg, ext_tg], ignore_index=True)
hist_tg = hist_tg.sort_values(["date", "game_id"]).reset_index(drop=True)
print(f"extended history: {len(ext_tg)} team-games added for Nov 15-25 (TOI pull rule)")

# goalie hook history (labels through Nov 14 + bank-window starters from box)
gh = labels.groupby(["game_id", "player_id"]).agg(date=("date", "first"),
                                                  hook_ev=("hook_flag", "max")).reset_index()
gh = pd.concat([gh, pd.DataFrame(ext_g)], ignore_index=True).sort_values(["date", "game_id"])

def trailing(df_row_date, df_row_gid, hist_df, key_col, key_val, ev_cols, window):
    g = hist_df[hist_df[key_col] == key_val]
    prior = g[(g.date < df_row_date) | ((g.date == df_row_date) & (g.game_id < df_row_gid))].tail(window)
    out = {"n": len(prior)}
    for c in ev_cols:
        out[c] = int(prior[c].sum()) if len(prior) else 0
    return out

# game_type for bank rows (playoffs impossible in Nov; all regular season = 2)
bank["game_type"] = 2
feat = []
for _, r in bank.iterrows():
    t = trailing(r.date, r.game_id_box, hist_tg, "team_abbr", r.team,
                 ["pull_ev", "hook_ev", "ot_ev", "so_ev"], 40)
    gg = trailing(r.date, r.game_id_box, gh, "player_id", r.player_id, ["hook_ev"], 30)
    feat.append({"n_team40": t["n"], "k_pull40": t["pull_ev"], "k_hook40": t["hook_ev"],
                 "k_ot40": t["ot_ev"], "k_so40": t["so_ev"],
                 "n_goalie30": gg["n"], "k_ghook30": gg["hook_ev"]})
bank = pd.concat([bank.reset_index(drop=True), pd.DataFrame(feat)], axis=1)
bank["mu"] = bank.mu_inv

# ---------- fit mixture on archive labels < Nov 2 2026, price the bank ----------
params = fit_mixture(labels[labels.date < "2026-11-02"])
bank["p_mix"], W = mixture_p_over(bank, params)
bank["p_base"] = bank.p_model

# ---------- walk-forward level guard (vectorized) ----------
bank = bank.sort_values(["game_date", "event_start_ts"]).reset_index(drop=True)
K, MU0 = 6.0, 24.0
cum_a = np.concatenate([[0.0], np.cumsum(bank.saves.values)])[:-1]
cum_m = np.concatenate([[0.0], np.cumsum(bank.mu.values)])[:-1]
bank["guard_factor"] = (cum_a + K * MU0) / (cum_m + K * MU0)
bank["mu_guarded"] = bank.mu * bank.guard_factor
bank["p_mix_guard"], _ = mixture_p_over(bank, params, mu_col="mu_guarded")
bank["p_base_guard"] = nb_p_over(bank.mu_guarded.values, 0.04, bank.line.values)

# ---------- metrics ----------
def logloss(p, y):
    p = np.clip(p, EPS, 1 - EPS)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))

def calib_slope(p, y):
    p = np.clip(p, EPS, 1 - EPS)
    x = np.log(p / (1 - p))
    X = np.column_stack([np.ones_like(x), x])
    beta = np.zeros(2)
    for _ in range(100):
        eta = X @ beta
        mu = 1 / (1 + np.exp(-eta))
        Wc = np.clip(mu * (1 - mu), 1e-9, None)
        z = eta + (y - mu) / Wc
        new = np.linalg.solve(X.T @ (X * Wc[:, None]), X.T @ (Wc * z))
        if np.max(np.abs(new - beta)) < 1e-10:
            beta = new
            break
        beta = new
    return float(beta[1])

y = bank.won_box.values
res = {"n": int(len(bank)),
       "count_bias_mu_minus_box": float((bank.mu - bank.saves).mean()),
       "count_bias_guarded": float((bank.mu * bank.guard_factor - bank.saves).mean())}
for tag, col in [("base", "p_base"), ("mix", "p_mix"), ("mix_guard", "p_mix_guard"),
                 ("base_guard", "p_base_guard")]:
    p = bank[col].values
    res[tag] = {"bias_pp": float((p.mean() - y.mean()) * 100),
                "logloss": float(logloss(p, y).mean()),
                "brier": float(np.mean((p - y) ** 2)),
                "slope": calib_slope(p, y)}

# cluster bootstrap (by game) for mix_guard realized bias — game aggregates
rng = np.random.default_rng(7)
ga = bank.groupby("game_key").agg(sp=("p_mix_guard", "sum"), sy=("won_box", "sum"),
                                  n=("won_box", "size")).values
G = len(ga)
idx = rng.integers(0, G, size=(4000, G))
samp = ga[idx]  # (B, G, 3)
diffs = (samp[:, :, 0].sum(axis=1) / samp[:, :, 2].sum(axis=1)
         - samp[:, :, 1].sum(axis=1) / samp[:, :, 2].sum(axis=1))
ci = np.percentile(diffs, [2.5, 97.5]) * 100
res["mix_guard_bias_ci95_pp"] = [float(ci[0]), float(ci[1])]
res["mix_guard_bias_cluster_se_pp"] = float(np.std(diffs) * 100)

# paired LL diffs vs baseline, game-clustered SE
def paired(dcol_p, base_p, yv, gids):
    d = logloss(dcol_p, yv) - logloss(base_p, yv)
    tmp = pd.DataFrame({"g": gids, "d": d})
    grp = tmp.groupby("g")["d"].agg(["sum", "count"])
    G = len(grp)
    resid = grp["sum"] - grp["count"] * d.mean()
    var = (G / (G - 1)) * float((resid ** 2).sum()) / (len(d) ** 2)
    return [float(d.mean()), float(np.sqrt(var))]

res["paired_ll_diff"] = {
    "mix_vs_base": paired(bank.p_mix.values, bank.p_base.values, y, bank.game_key.values),
    "mix_guard_vs_base": paired(bank.p_mix_guard.values, bank.p_base.values, y, bank.game_key.values),
}

# vs market (bank's p_market, as banked): mean diff + OLS slope of
# p_market on p_model (the ruling's live-read formulation)
def ols_slope(x, yv):
    X = np.column_stack([np.ones_like(x), x])
    beta, *_ = np.linalg.lstsq(X, yv, rcond=None)
    return float(beta[1])

res["vs_market"] = {
    "mean_pmixguard_minus_pmarket_pp": float((bank.p_mix_guard - bank.p_market).mean() * 100),
    "slope_pmarket_on_pmixguard_ols": ols_slope(bank.p_mix_guard.values, bank.p_market.values),
    "mean_pbase_minus_pmarket_pp": float((bank.p_base - bank.p_market).mean() * 100),
    "slope_pmarket_on_pbase_ols": ols_slope(bank.p_base.values, bank.p_market.values),
}
res["guard_factor_range"] = [float(bank.guard_factor.min()), float(bank.guard_factor.max())]
res["params"] = params

bank.to_parquet(f"{OUT}/bank_grades.parquet", index=False)
with open(f"{OUT}/bank_results.json", "w") as f:
    json.dump(res, f, indent=2, default=str)
print(json.dumps({k: v for k, v in res.items() if k != "params"}, indent=2))
print("\ncomponent params (fit < 2026-11-02):")
print(json.dumps(params, indent=2))
