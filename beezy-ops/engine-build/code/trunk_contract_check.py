"""ENGINE-01 stage 5: trunk contract validator (Neon's Dec 3 item).

Runs on the BUILT tables; nothing downstream ships unless every check
passes. Checks:
  0. input receipt hashes match receipts.json (refuse-to-fit, M13(1));
  1. schema / dtypes of every shipped table;
  2. regime probabilities sum to 1 per team-game (T1 weights, T2 weights);
  3. regime-conditional minutes conservation per team-game per regime:
     comp and blowout means sum to 240, OT means to the T1 OT regime
     total, foul means to 240;
  4. zero NaNs in required columns; every row with a reject_reason is
     counted and every NaN-free contract column is asserted;
  5. pre-tip monotonicity: priors-v2 last_update_date < game_date on
     every snapshot; T1 asof_date < game_date wherever history exists;
  6. quarantine manifest: exactly 25 rows, all 2025-26 playoffs, and T2
     flags exactly those games;
  7. consumer dry-runs:
     a. quadrature consumer over the T2 mixture (15-point Gauss-Hermite
        on the regime normals composed with regime weights and the foul
        component): threshold probabilities in [0,1] and monotone in
        the line;
     b. Monte Carlo consumer via minutes_sampler: 50 games x 4,000
        draws, float32, exact per-draw team sums (240 or 240 + 25*k);
     c. Stage-1-style harness consumer over priors v2: pre-game
        predictive rows join cleanly to realized outcomes.
Writes outputs/validator_results.json; exits nonzero on any failure.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
from numpy.polynomial.hermite_e import hermegauss
from scipy.stats import norm

import common as C

from minutes_sampler import draw_minutes_game

results = {"checks": []}
failures = []


def check(name, ok, detail=""):
    results["checks"].append({"check": name, "pass": bool(ok),
                              "detail": str(detail)[:500]})
    if not ok:
        failures.append(name)
    print(("PASS " if ok else "FAIL ") + name + "  " + str(detail)[:200])


# 0. receipts
try:
    rec = C.verify_receipts()
    check("receipt_hashes_match", True, rec)
except Exception as e:  # noqa: BLE001
    check("receipt_hashes_match", False, e)

team_game = pd.read_parquet(f"{C.TABLES}/team_game.parquet")
t1 = pd.read_parquet(f"{C.TABLES}/t1_game_priors.parquet")
t2 = pd.read_parquet(f"{C.TABLES}/t2_minutes_mixture.parquet")
snap = pd.read_parquet(f"{C.TABLES}/priors_v2_snapshots.parquet")
qm = pd.read_parquet(f"{C.TABLES}/quarantine_manifest.parquet")

# 1. schema
req = {
    "team_game": {"game_id": "int", "team_id": "int", "pts": "float",
                  "game_date": "datetime"},
    "t1": {"game_id": "int", "pace_g": "float", "pts_pred": "float",
           "margin_mean": "float", "sigma_global": "float",
           "w_competitive": "float", "w_blowout": "float", "w_ot": "float"},
    "t2": {"game_id": "int", "person_id": "int", "mu_comp": "float",
           "mu_blow": "float", "mu_ot": "float", "mu_foul": "float",
           "p_foul": "float", "exp_minutes": "float"},
    "priors_v2_snapshots": {"game_id": "int", "person_id": "int",
                            "min_mu": "float", "min_var": "float"},
}
frames = {"team_game": team_game, "t1": t1, "t2": t2,
          "priors_v2_snapshots": snap}
for name, cols in req.items():
    df = frames[name]
    ok = True
    for col, kind in cols.items():
        if col not in df.columns:
            ok = False
            break
        dt = df[col].dtype
        if kind == "int" and not str(dt).startswith(("int", "Int")):
            ok = False
            break
        if kind == "float" and not str(dt).startswith(("float", "int")):
            ok = False
            break
        if kind == "datetime" and "datetime" not in str(dt):
            ok = False
            break
    check(f"schema_{name}", ok, f"{len(df)} rows")

# 2. regime weights sum to 1
for nm, df in (("t1", t1), ("t2", t2)):
    s = df["w_competitive"] + df["w_blowout"] + df["w_ot"]
    check(f"regime_weights_sum_1_{nm}",
          bool(np.allclose(s, 1.0, atol=1e-6)),
          f"max dev {float(np.max(np.abs(s - 1))):.2e}")

# 3. minutes conservation per team-game per regime
g = t2.groupby(["game_id", "team_id"]).agg(
    mu_comp=("mu_comp", "sum"), mu_blow=("mu_blow", "sum"),
    mu_ot=("mu_ot", "sum"), mu_foul=("mu_foul", "sum"),
    ot_tot=("ot_regime_total", "first")).reset_index()
for col, tgt in (("mu_comp", 240.0), ("mu_blow", 240.0), ("mu_foul", 240.0)):
    dev = float(np.max(np.abs(g[col] - tgt)))
    check(f"minutes_conservation_{col}", dev <= 1.0, f"max dev {dev:.4f}")
dev_ot = float(np.max(np.abs(g["mu_ot"] - g["ot_tot"])))
check("minutes_conservation_mu_ot", dev_ot <= 1.0, f"max dev {dev_ot:.4f}")

# 4. NaNs / reject reasons
for nm, df, cols in (
        ("t1", t1, ["pace_g", "pts_pred", "margin_mean", "sigma_global",
                    "w_competitive", "w_blowout", "w_ot"]),
        ("t2", t2, ["mu_comp", "sd_comp", "mu_blow", "sd_blow", "mu_ot",
                    "sd_ot", "p_foul", "mu_foul", "sd_foul", "exp_minutes"]),
        ("priors", snap, ["min_mu", "min_var", "pts36_mu", "pts36_var"])):
    n_nan = int(df[cols].isna().sum().sum())
    check(f"zero_nan_{nm}", n_nan == 0, f"NaNs {n_nan}")
n_rej_t1 = int(t1["reject_reason"].notna().sum())
n_rej_t2 = int(t2["reject_reason"].notna().sum())
check("reject_reasons_typed", n_rej_t1 == 4 and n_rej_t2 == 0,
      f"t1 rejected rows {n_rej_t1} (2 no-history games x 2 teams); "
      f"t2 rejected rows {n_rej_t2}")

# 5. pre-tip monotonicity
snap_dates = pd.to_datetime(snap["game_date"])
check("priors_pretip_monotonic",
      bool((snap["last_update_date"].isna()
            | (snap["last_update_date"] < snap_dates)).all()),
      "last_update_date < game_date or null (no prior games)")
t1d = t1.dropna(subset=["asof_date"])
check("t1_pretip_monotonic",
      bool((t1d["asof_date"] < t1d["game_date"]).all()),
      f"{len(t1d)} dated rows")

# 6. quarantine
check("quarantine_manifest_25",
      len(qm) == 25 and bool((qm["season"] == "2025-26").all())
      and bool((qm["season_type"] == "playoffs").all()),
      f"{len(qm)} rows")
check("t2_quarantine_flags",
      set(t2.loc[t2["in_quarantine"], "game_id"].unique())
      == set(qm["game_id"]),
      f"{t2['in_quarantine'].sum()} flagged player-games")

# 7a. quadrature consumer dry-run
gh_x, gh_w = hermegauss(15)
gh_w = gh_w / np.sqrt(2 * np.pi)
sample = t2.sample(n=min(2000, len(t2)), random_state=7)
lines = np.array([10.5, 15.5, 20.5, 25.5, 30.5])
probs = np.zeros((len(sample), len(lines)))
wts = np.column_stack([sample["w_competitive"] * (1 - sample["p_foul"]),
                       sample["w_blowout"] * (1 - sample["p_foul"]),
                       sample["w_ot"] * (1 - sample["p_foul"]),
                       sample["p_foul"]])
mus = np.column_stack([sample["mu_comp"], sample["mu_blow"],
                       sample["mu_ot"], sample["mu_foul"]])
sds = np.column_stack([sample["sd_comp"], sample["sd_blow"],
                       sample["sd_ot"], sample["sd_foul"]])
for j, line in enumerate(lines):
    cdf = np.zeros(len(sample))
    for k in range(4):
        pts = mus[:, k][:, None] + sds[:, k][:, None] * gh_x[None, :]
        cdf += wts[:, k] * (gh_w[None, :] * (pts > line)).sum(axis=1)
    probs[:, j] = cdf
mono = bool(np.all(np.diff(probs, axis=1) <= 1e-9))
inrange = bool(probs.min() >= 0 and probs.max() <= 1)
check("quadrature_consumer_dryrun", mono and inrange,
      f"monotone {mono}, range [{probs.min():.3f}, {probs.max():.3f}]")

# 7b. MC consumer dry-run (chunked <= 50 games, 4,000 draws, float32)
rng = np.random.default_rng(20261202)
games50 = t2["game_id"].drop_duplicates().sample(n=50, random_state=3)
max_sum_dev = 0.0
for gid in games50:
    sub = t2[t2["game_id"] == gid]
    draws, _regime, _otp = draw_minutes_game(sub, 4000, rng)
    assert draws.dtype == np.float32
    for tid, idx in sub.groupby("team_id").groups.items():
        rows = [sub.index.get_loc(i) for i in idx]
        tot = draws[:, rows].sum(axis=1)
        allowed = np.array([240.0, 240.0 + 25.0, 240.0 + 50.0])
        dev = float(np.max(np.min(np.abs(tot[:, None] - allowed[None, :]),
                                  axis=1)))
        max_sum_dev = max(max_sum_dev, dev)
check("mc_consumer_dryrun_exact_sums", max_sum_dev <= 0.05,
      f"max per-draw team-sum deviation {max_sum_dev:.4f} min over 50 games")

# 7c. harness consumer: priors join to realized outcomes without NaNs
pg = pd.read_parquet(f"{C.DUCK02}/player_game_repaired.parquet",
                     columns=["game_id", "person_id", "minutes_official",
                              "minutes"])
m = snap.merge(pg, on=["game_id", "person_id"], how="inner")
check("priors_harness_join", len(m) == len(snap) and m["min_mu"].notna().all(),
      f"{len(m)} joined rows")

results["all_pass"] = len(failures) == 0
results["failures"] = failures
C.save_json(results, "validator_results.json")
print("VALIDATOR:", "ALL PASS" if not failures else f"FAILURES {failures}")
sys.exit(0 if not failures else 1)
