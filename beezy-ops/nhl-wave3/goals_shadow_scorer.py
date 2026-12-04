"""NHL GOALS SHADOW SCORER — wires the EXISTING trained goals bundle
(XGBoost + NegBin, bundle version pinned at load, canary-checked) into a
Kalshi KXNHLGOAL shadow evaluator per RUL-20261201 Q3.

SHADOW ONLY. There is no order path in this file: no submission imports,
no arming, no locks. It reads predictions + Kalshi quotes + panel fairs,
banks every scored row as JSONL, and writes a per-slate summary.

Cohorts (RUL-20261201):
  A (panel-matched at the identical strike): p_blend = 0.35*p_model +
     0.65*p_panel. Two parallel gating arms:
       HARD: p_panel > ask + fee AND p_blend >= ask + fee + 2.5c
       SOFT: p_panel >= ask + fee - 1.5c AND p_blend >= ask + fee + 2.5c
             AND |p_model - p_panel| <= 10pp
  B (panel-unmatched): p_eval = p_model; fire if p_model >= ask + fee + 3.5c.
Every row carries the NHL-XG-01 trailing danger aggregates as a WITNESS
column (never an input to any price).

Inputs are adapter-shaped so the same scorer runs on banked data (dry
run) and on live slates:
  --preds   JSONL {game_key, player_id, player, team, opp, mu, alpha}
  --kalshi  JSONL {ticker, game_code, player, strike, yes_bid, yes_ask,
                   no_bid, no_ask, ts_iso}
  --panel   JSONL {game_code, player, strike, p_panel_over, n_books}
            (may be embedded in --kalshi rows instead)
  --date    slate date (YYYY-MM-DD) for the bank file name
Outputs: shadow_bank/<date>.jsonl + shadow_bank/<date>.summary.json
"""
import argparse, json, math, os, sys
import numpy as np
import pandas as pd
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
BANK = os.path.join(HERE, "shadow_bank")
W_MODEL, W_PANEL = 0.35, 0.65
EV_FLOOR_MATCHED = 0.025
EV_FLOOR_UNMATCHED = 0.035
SOFT_RELAX = 0.015
SOFT_MAX_DIVERGENCE = 0.10
MIN_LOT = 4  # fee sized at the desk's min-lot probe, as in the canary

def taker_fee_per_contract(price: float, contracts: int = MIN_LOT) -> float:
    """Replica of mlb.execution.kalshi.fees.taker_fee semantics:
    ceil to the centicent of 0.07 * C * p * (1-p), per contract."""
    if price <= 0.0 or price >= 1.0:
        return 0.0
    total = 0.07 * contracts * price * (1.0 - price)
    return math.ceil(total * 10000) / 10000 / contracts

def nb_p_over(mu: float, alpha: float, strike: float) -> float:
    r = 1.0 / alpha
    return float(1.0 - stats.nbinom.cdf(int(np.floor(strike)), r, r / (r + mu)))

def load_witness():
    """Trailing danger aggregates (pre-game safe trail_* columns) from the
    NHL-XG-01 layer; most recent player-game strictly before the slate."""
    p = "/home/hatch/workspace/beezy/nhl-danger/out/player_game_danger.parquet"
    d = pd.read_parquet(p, columns=["player_id", "date", "trail_game_att",
                                    "trail_game_xg", "trail_game_hd", "trail_game_reb"])
    d["date"] = pd.to_datetime(d.date)
    return d.sort_values("date")

def witness_for(wit: pd.DataFrame, player_id: int, slate_date: pd.Timestamp):
    sub = wit[(wit.player_id == player_id) & (wit.date < slate_date)]
    if not len(sub):
        return {"witness_trail_att_pg": None, "witness_trail_xg_pg": None,
                "witness_trail_hd_pg": None, "witness_trail_reb_pg": None,
                "witness_vintage": None}
    r = sub.iloc[-1]
    return {"witness_trail_att_pg": float(r.trail_game_att),
            "witness_trail_xg_pg": float(r.trail_game_xg),
            "witness_trail_hd_pg": float(r.trail_game_hd),
            "witness_trail_reb_pg": float(r.trail_game_reb),
            "witness_vintage": str(r.date.date())}

def norm_name(s: str) -> str:
    return " ".join(str(s).lower().replace(".", " ").split())

def score_slate(preds, kalshi, panel, slate_date: str) -> tuple[list[dict], dict]:
    wit = load_witness()
    sd = pd.Timestamp(slate_date)
    pred_idx = {}
    for p in preds:
        pred_idx[(p["game_code"], norm_name(p["player"]))] = p
    panel_idx = {}
    for p in panel or []:
        panel_idx[(p["game_code"], norm_name(p["player"]), float(p["strike"]))] = p
    rows, seen = [], set()
    for k in kalshi:
        key = (k["ticker"],)
        if key in seen:
            continue
        seen.add(key)
        strike = float(k["strike"])
        pr = pred_idx.get((k["game_code"], norm_name(k["player"])))
        pan = panel_idx.get((k["game_code"], norm_name(k["player"]), strike))
        if pan is None and "p_panel_over" in k:
            pan = {"p_panel_over": k.get("p_panel_over"), "n_books": k.get("n_books")}
        row = {"slate_date": slate_date, "ticker": k["ticker"],
               "game_code": k["game_code"], "player": k["player"], "strike": strike,
               "ts": k.get("ts_iso"), "yes_bid": k.get("yes_bid"), "yes_ask": k.get("yes_ask"),
               "no_bid": k.get("no_bid"), "no_ask": k.get("no_ask"),
               "depth_yes_cts": k.get("depth_yes_cts"), "depth_no_cts": k.get("depth_no_cts")}
        if pr is None:
            row.update({"scored": False, "reason": "NO_MODEL_PREDICTION"})
            rows.append(row); continue
        mu, alpha = float(pr["mu"]), float(pr["alpha"])
        p_model = nb_p_over(mu, alpha, strike)
        row.update({"scored": True, "player_id": pr.get("player_id"), "mu": mu,
                    "alpha": alpha, "p_model": p_model})
        row.update(witness_for(wit, pr.get("player_id"), sd) if pr.get("player_id")
                   else {"witness_trail_att_pg": None, "witness_trail_xg_pg": None,
                         "witness_trail_hd_pg": None, "witness_trail_reb_pg": None,
                         "witness_vintage": None})
        p_panel = pan.get("p_panel_over") if pan else None
        matched = p_panel is not None and pan.get("n_books") is not None and pan["n_books"] >= 2
        row["n_books"] = pan.get("n_books") if pan else None
        row["p_panel"] = p_panel
        for side in ("yes", "no"):
            ask = k.get(f"{side}_ask")
            if ask is None:
                row[f"{side}_fire_hard"] = row[f"{side}_fire_soft"] = row[f"{side}_fire_unmatched"] = None
                continue
            fee = taker_fee_per_contract(float(ask))
            row[f"{side}_fee_per"] = fee
            if side == "yes":
                pm, pp = p_model, p_panel
            else:
                pm = 1.0 - p_model
                pp = (1.0 - p_panel) if p_panel is not None else None
            if matched:
                p_blend = W_MODEL * pm + W_PANEL * pp
                row[f"{side}_p_blend"] = p_blend
                row[f"{side}_fire_hard"] = bool(pp > ask + fee and p_blend >= ask + fee + EV_FLOOR_MATCHED)
                row[f"{side}_fire_soft"] = bool(pp >= ask + fee - SOFT_RELAX and
                                                p_blend >= ask + fee + EV_FLOOR_MATCHED and
                                                abs(pm - pp) <= SOFT_MAX_DIVERGENCE)
                row[f"{side}_fire_unmatched"] = False
            else:
                row[f"{side}_p_blend"] = None
                row[f"{side}_fire_hard"] = row[f"{side}_fire_soft"] = False
                row[f"{side}_fire_unmatched"] = bool(pm >= ask + fee + EV_FLOOR_UNMATCHED)
        row["cohort"] = "A_matched" if matched else "B_unmatched"
        rows.append(row)
    scored = [r for r in rows if r.get("scored")]
    summary = {
        "slate_date": slate_date, "rows_total": len(rows), "rows_scored": len(scored),
        "rows_no_prediction": len(rows) - len(scored),
        "cohort_A_matched": sum(1 for r in scored if r["cohort"] == "A_matched"),
        "cohort_B_unmatched": sum(1 for r in scored if r["cohort"] == "B_unmatched"),
        "matched_share_scored": (float(np.mean([r["cohort"] == "A_matched" for r in scored]))
                                 if scored else None),
        "fires_hard": sum(1 for r in scored for s in ("yes", "no") if r.get(f"{s}_fire_hard")),
        "fires_soft_only": sum(1 for r in scored for s in ("yes", "no")
                               if r.get(f"{s}_fire_soft") and not r.get(f"{s}_fire_hard")),
        "fires_unmatched": sum(1 for r in scored for s in ("yes", "no") if r.get(f"{s}_fire_unmatched")),
        "witness_coverage": (float(np.mean([r.get("witness_trail_xg_pg") is not None for r in scored]))
                             if scored else None),
    }
    return rows, summary

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preds", required=True)
    ap.add_argument("--kalshi", required=True)
    ap.add_argument("--panel")
    ap.add_argument("--date", required=True)
    a = ap.parse_args()
    preds = [json.loads(l) for l in open(a.preds) if l.strip()]
    kalshi = [json.loads(l) for l in open(a.kalshi) if l.strip()]
    panel = [json.loads(l) for l in open(a.panel) if l.strip()] if a.panel else None
    rows, summary = score_slate(preds, kalshi, panel, a.date)
    os.makedirs(BANK, exist_ok=True)
    with open(os.path.join(BANK, f"{a.date}.jsonl"), "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    with open(os.path.join(BANK, f"{a.date}.summary.json"), "w") as f:
        json.dump(summary, f, indent=1)
    print(json.dumps(summary, indent=1))

if __name__ == "__main__":
    main()
