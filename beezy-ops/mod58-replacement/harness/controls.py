"""MOD-58 replacement decision-layer market controls (Astra Ultra ruling, 2026-12-20, sections 2-3).

Four policies evaluated on IDENTICAL opportunity sets (abstentions retained as rows):
  1. consensus : fair F = q_consensus (target-excluded consensus alone)
  2. blend     : logit F = logit q + c * (logit p_model_cal - logit q), c in [0,1] shrunk to 0
  3. anchor    : F = logistic[ logit q_pre + beta * (logit p_post - logit p_pre) ],
                 where p_post := p_model_cal (current calibrated model prob),
                 p_pre := model prob at the pre-event anchor, q_pre := consensus at the anchor.
  4. no_trade  : never trades; net return exactly zero.

Trade rule (per task spec, ruling edge/ROI definitions):
  trade iff  F - ask - fee_eff >= 0.02  AND  (F - ask - fee_eff)/(ask + fee_eff) >= 0.025
  size traded = min(available size, cap). Capital at risk per contract = ask + fee_eff.
  Payoff per contract: y=1 -> 1 - ask - fee_eff ; y=0 -> -(ask + fee_eff).

Fee rounding: fee_eff = ceil(fee * 100)/100 per contract (venue fees round UP to the
whole cent; a 1e-9 tolerance prevents float dust from rounding an exact cent up).
`fee` in the input frame is the raw per-contract fee quoted by the venue.

Input frame columns: game_id, date, opportunity_id, y, p_model_cal, q_consensus,
q_pre, p_pre, ask, fee, size, target_book. Probabilities are for the traded side's
contract (the side whose ask is quoted); y is that side's win indicator.
Rows with missing inputs for a policy keep the row; that policy abstains on it.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.special import expit, logit

EDGE_MIN = 0.02
ROI_MIN = 0.025
C_GRID = np.round(np.arange(0.0, 1.0001, 0.02), 4)
BETA_GRID = np.round(np.arange(0.0, 1.0001, 0.02), 4)
SHRINK_LAMBDA = 0.002  # nats penalty per unit c^2 / beta^2: shrinks the fit toward 0
POLICIES = ("consensus", "blend", "anchor", "no_trade")


def fee_effective(fee):
    """Round a per-contract fee UP to the whole cent (exact venue fee rounding)."""
    f = np.asarray(fee, dtype=float)
    return np.ceil(f * 100.0 - 1e-9) / 100.0


def _clip(p):
    return np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)


def fair_consensus(df: pd.DataFrame) -> np.ndarray:
    return _clip(df["q_consensus"].to_numpy(float))


def fair_blend(df: pd.DataFrame, c: float) -> np.ndarray:
    q = _clip(df["q_consensus"].to_numpy(float))
    p = _clip(df["p_model_cal"].to_numpy(float))
    return expit(logit(q) + float(c) * (logit(p) - logit(q)))


def fair_anchor(df: pd.DataFrame, beta: float) -> np.ndarray:
    q_pre = df["q_pre"].to_numpy(float)
    p_pre = df["p_pre"].to_numpy(float)
    p_post = df["p_model_cal"].to_numpy(float)
    ok = np.isfinite(q_pre) & np.isfinite(p_pre) & np.isfinite(p_post)
    out = np.full(len(df), np.nan)
    if ok.any():
        out[ok] = expit(logit(_clip(q_pre[ok])) + float(beta) * (logit(_clip(p_post[ok])) - logit(_clip(p_pre[ok]))))
    return out


def _logloss(y: np.ndarray, p: np.ndarray) -> float:
    p = _clip(p)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log1p(-p)))


def _fit_scalar(frame: pd.DataFrame, kind: str) -> tuple[float, list[dict]]:
    """Grid-fit c or beta on the first 2/3 (chronological), penalized toward 0."""
    df = frame.sort_values(["date", "opportunity_id"], kind="mergesort").reset_index(drop=True)
    n = len(df)
    cut = max(1, int(round(n * 2 / 3)))
    fit_df = df.iloc[:cut]
    y = fit_df["y"].to_numpy(float)
    grid = C_GRID if kind == "blend" else BETA_GRID
    curve = []
    best_val, best_obj = None, np.inf
    for v in grid:
        f = fair_blend(fit_df, v) if kind == "blend" else fair_anchor(fit_df, v)
        ok = np.isfinite(f)
        if ok.sum() < 10:
            continue
        ll = _logloss(y[ok], f[ok])
        obj = ll + SHRINK_LAMBDA * float(v) ** 2
        curve.append({"value": float(v), "ll": ll, "objective": obj, "n": int(ok.sum())})
        if obj < best_obj:
            best_obj, best_val = obj, float(v)
    if best_val is None:
        raise ValueError(f"cannot fit {kind}: too few usable rows")
    return best_val, curve


def fit_decision_layer(calibration_frame: pd.DataFrame) -> dict:
    """Fit c and beta by chronological inner validation; select blend vs anchor on
    the final chronological third (selection block), per the ruling: select on a
    calibration block, then freeze for a separate chronological test."""
    df = calibration_frame.sort_values(["date", "opportunity_id"], kind="mergesort").reset_index(drop=True)
    n = len(df)
    cut = max(1, int(round(n * 2 / 3)))
    sel = df.iloc[cut:]
    c, c_curve = _fit_scalar(df, "blend")
    beta, beta_curve = _fit_scalar(df, "anchor")
    y = sel["y"].to_numpy(float)
    scores = {}
    for name, f in (("blend", fair_blend(sel, c)), ("anchor", fair_anchor(sel, beta)),
                    ("consensus", fair_consensus(sel))):
        ok = np.isfinite(f)
        scores[name] = _logloss(y[ok], f[ok]) if ok.sum() >= 5 else float("inf")
    selected = "blend" if scores["blend"] <= scores["anchor"] else "anchor"
    return {
        "c": c, "beta": beta, "selected": selected,
        "selection_block_ll": scores,
        "selection_block_n": int(len(sel)),
        "c_curve": c_curve, "beta_curve": beta_curve,
        "edge_min": EDGE_MIN, "roi_min": ROI_MIN, "shrink_lambda": SHRINK_LAMBDA,
    }


def paired_game_ll(frame: pd.DataFrame, p_candidate: np.ndarray, p_reference: np.ndarray,
                   draws: int = 20_000, seed: int = 58) -> dict:
    """Ruling fragment, adapted: equal-game paired LL with game-cluster bootstrap.
    Asserts a fixed manifest: unique opportunity_id, no missing y/p (no inner-join
    away of failures)."""
    assert not frame["opportunity_id"].duplicated().any()
    work = pd.DataFrame({"game_id": frame["game_id"].to_numpy(),
                         "y": frame["y"].to_numpy(float),
                         "pc": np.asarray(p_candidate, float),
                         "pr": np.asarray(p_reference, float)})
    assert work[["y", "pc", "pr"]].notna().all().all()

    def ll(p):
        p = np.clip(p, 1e-8, 1 - 1e-8)
        yv = work["y"].to_numpy()
        return -(yv * np.log(p) + (1 - yv) * np.log1p(-p))

    delta = ll(work["pc"]) - ll(work["pr"])
    per_game = work.assign(delta=delta).groupby("game_id", sort=True)["delta"].mean().to_numpy()
    rng = np.random.default_rng(seed)
    boot = np.empty(draws)
    for start in range(0, draws, 1000):
        count = min(1000, draws - start)
        ix = rng.integers(0, len(per_game), size=(count, len(per_game)))
        boot[start:start + count] = per_game[ix].mean(axis=1)
    return {"equal_game_dLL": float(per_game.mean()),
            "event_weighted_dLL": float(delta.mean()),
            "ci95": [float(x) for x in np.quantile(boot, [.025, .975])],
            "n_games": int(len(per_game))}


def _policy_fairs(df: pd.DataFrame, selected: dict) -> dict[str, np.ndarray]:
    return {"consensus": fair_consensus(df),
            "blend": fair_blend(df, selected["c"]),
            "anchor": fair_anchor(df, selected["beta"]),
            "no_trade": fair_consensus(df)}  # fair shown for LL context; never trades


def evaluate_policies(test_frame: pd.DataFrame, selected: dict, cap: float = 10.0,
                      edge_min: float = EDGE_MIN, roi_min: float = ROI_MIN) -> dict:
    """Evaluate all four policies on the identical opportunity set.

    Returns per-policy table, per-opportunity detail (one row per opportunity per
    policy, abstentions retained), paired-LL of blend/anchor vs consensus, and
    incremental-vs-consensus economics per game."""
    df = test_frame.sort_values(["date", "opportunity_id"], kind="mergesort").reset_index(drop=True)
    assert not df["opportunity_id"].duplicated().any(), "manifest must have unique opportunity_id"
    y = df["y"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    fee_eff = fee_effective(df["fee"].to_numpy(float))
    avail = df["size"].to_numpy(float)
    fairs = _policy_fairs(df, selected)
    n_games = df["game_id"].nunique()
    detail_rows, table = [], {}
    pnl_by_policy_game: dict[str, pd.Series] = {}
    for pol in POLICIES:
        F = fairs[pol]
        edge = F - ask - fee_eff
        with np.errstate(divide="ignore", invalid="ignore"):
            roi = edge / (ask + fee_eff)
        signal = np.isfinite(F) & np.isfinite(edge) & (edge >= edge_min) & (roi >= roi_min)
        trade = signal & (pol != "no_trade")
        qty = np.where(trade, np.minimum(np.nan_to_num(avail, nan=0.0), cap), 0.0)
        stake = qty * (ask + fee_eff)
        payoff = np.where(y == 1, 1.0 - ask - fee_eff, -(ask + fee_eff))
        pnl = qty * payoff
        detail_rows.append(pd.DataFrame({
            "opportunity_id": df["opportunity_id"], "game_id": df["game_id"],
            "date": df["date"], "policy": pol, "fair": F, "edge": edge, "roi": roi,
            "signal": signal, "traded": trade & (qty > 0), "qty": qty,
            "stake": stake, "pnl": pnl}))
        total_stake = float(stake.sum())
        total_pnl = float(pnl.sum())
        by_game_pnl = pd.Series(pnl).groupby(df["game_id"].to_numpy()).sum()
        pnl_by_policy_game[pol] = by_game_pnl
        by_game_stake = pd.Series(stake).groupby(df["game_id"].to_numpy()).sum()
        conc = float(by_game_stake.max() / total_stake) if total_stake > 0 else 0.0
        table[pol] = {
            "n_opportunities": int(len(df)), "n_games": int(n_games),
            "n_signals": int(signal.sum()), "n_trades": int((trade & (qty > 0)).sum()),
            "coverage": float((trade & (qty > 0)).mean()),
            "turnover_stake": total_stake,
            "net_pnl": total_pnl,
            "net_per_game": total_pnl / n_games if n_games else 0.0,
            "net_per_unit_at_risk": (total_pnl / total_stake) if total_stake > 0 else 0.0,
            # ask in this frame IS the simulated order-arrival ask, so survival is
            # trades/signals by construction; a pre-arrival ask column would replace it.
            "price_survival": (float((trade & (qty > 0)).sum() / signal.sum()) if signal.sum() else 0.0),
            "concentration_top_game_stake_share": conc,
        }
    detail = pd.concat(detail_rows, ignore_index=True)
    # Paired LL vs consensus on rows where both fairs are finite (anchor may abstain).
    paired = {}
    for pol in ("blend", "anchor"):
        ok = np.isfinite(fairs[pol]) & np.isfinite(fairs["consensus"])
        if ok.sum() >= 5 and df.loc[ok, "game_id"].nunique() >= 2:
            paired[pol + "_vs_consensus"] = paired_game_ll(df[ok], fairs[pol][ok], fairs["consensus"][ok])
    # Incremental economics vs consensus, equal-game.
    inc = {}
    cons = pnl_by_policy_game["consensus"]
    for pol in ("blend", "anchor", "no_trade"):
        d = (pnl_by_policy_game[pol] - cons).reindex(sorted(set(df["game_id"])), fill_value=0.0)
        inc[pol] = {"incremental_net_per_game": float(d.mean()),
                    "incremental_net_total": float(d.sum()),
                    "games_better": int((d > 0).sum()), "games_worse": int((d < 0).sum())}
    return {"policies": table, "paired_ll": paired, "incremental_vs_consensus": inc,
            "detail": detail, "selected": {k: selected[k] for k in ("c", "beta", "selected")},
            "cap": cap, "n_games": int(n_games)}
