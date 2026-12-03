#!/usr/bin/env python3
"""Canary sizing: config-driven quarter-Kelly with the $10 cap.

The sizing MATH is the order path's (props_taker_desk/order_path/
canary_sizing.py: blended probability, quarter-Kelly stake, min lot,
touch clip, free-cash buffer, cumulative-loss halt). This module is
the canary's config layer over it:

  * canary_config.json (this folder) carries the Kelly fraction, the
    per-market cap, and the combined-bet group cap. Nothing about
    sizing is hardcoded here; editing the config changes behavior
    (proven in the canary tests).
  * Loading the config applies the fraction and cap onto the
    canary_sizing module's documented knobs.
  * annotate_decisions() stamps desk decision rows with the canary
    size for every FIRE and enforces the standing doctrine that
    correlated same-day exposure is ONE combined bet: all strikes
    and sides on one player-game form a group whose total canary
    cost may not exceed the group cap. A fire that would push its
    group over the cap is REFUSED (never trimmed), with the refusal
    recorded on the row.

Annotation is measurement only: it never submits anything and never
changes the desk's own decision rows; it returns annotated copies.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DESK_DIR = HERE.parent / "props_taker_desk"
sys.path.insert(0, str(DESK_DIR / "order_path"))

import canary_sizing as CS  # noqa: E402

CONFIG_PATH = HERE / "canary_config.json"


def load_config(path: Path = CONFIG_PATH) -> dict:
    return json.loads(path.read_text())


def apply_config(cfg: dict | None = None) -> dict:
    """Apply the config's knobs to the order path's sizing module."""
    cfg = cfg or load_config()
    CS.KELLY_FRACTION = float(cfg["kelly_fraction"])
    CS.MARKET_CAP_USD = float(cfg["market_cap_usd"])
    CS.MIN_LOT_CONTRACTS = int(cfg["min_lot_contracts"])
    CS.TOUCH_CLIP_FRAC = float(cfg["touch_clip_fraction"])
    CS.TOUCH_MIN_USD = float(cfg["touch_min_usd_for_full_clip"])
    CS.CUM_HALT_USD = float(cfg["cumulative_loss_halt_usd"])
    CS.FREE_CASH_BUFFER_USD = float(cfg["free_cash_buffer_usd"])
    return cfg


def load_bankroll(cfg: dict | None = None) -> float:
    cfg = cfg or load_config()
    path = (HERE / cfg["bankroll_file"]).resolve()
    return float(json.loads(path.read_text())["bankroll_usd"])


def size_fire(p_blend_side: float, ask: float, touch_usd: float,
              bankroll: float) -> dict:
    """One fire's canary size (the order path's kelly_size, with the
    config applied). p_blend_side is the desk's blended probability
    for the side being bought; ask is that side's touch price."""
    apply_config()
    return CS.kelly_size(p_blend_side, ask, touch_usd, bankroll)


def annotate_decisions(rows: list[dict], bankroll: float | None = None,
                       cfg: dict | None = None) -> list[dict]:
    """Return annotated copies of desk decision rows: every FIRE
    gets canary_contracts / canary_cost_usd / canary_refusal, with
    the combined-bet group rule applied per (date, game, player)."""
    cfg = apply_config(cfg)
    bankroll = load_bankroll(cfg) if bankroll is None else bankroll
    group_cap = float(cfg["group_combined_cap_usd"])
    group_spent: dict[tuple, float] = {}
    out: list[dict] = []
    for r in rows:
        r = dict(r)
        if r.get("reason") not in ("FIRE", "FIRE_NO_WITNESS"):
            out.append(r)
            continue
        # Desk decision schema: p_blend_side is the blended
        # probability for the side being bought, ask_side its touch
        # price, depth_side the touch depth in contracts.
        p_side = r.get("p_blend_side")
        ask = r.get("ask_side")
        depth = r.get("depth_side")
        if p_side is None:
            # No witness, no blend. The standing doctrine sizes off
            # the BLENDED probability only; a raw model probability
            # is never sized. Named refusal, not a silent skip.
            r["canary_refusal"] = "NO_BLEND_NO_WITNESS"
            r["canary_contracts"] = 0
            r["canary_cost_usd"] = 0.0
            out.append(r)
            continue
        if ask is None or depth is None:
            r["canary_refusal"] = "MISSING_INPUTS"
            r["canary_contracts"] = 0
            r["canary_cost_usd"] = 0.0
            out.append(r)
            continue
        touch_usd = float(depth) * float(ask)
        sized = CS.kelly_size(float(p_side), float(ask), touch_usd,
                              bankroll)
        key = (r.get("date"), r.get("game"), r.get("player"))
        spent = group_spent.get(key, 0.0)
        if sized["refusal"]:
            r["canary_refusal"] = sized["refusal"]
            r["canary_contracts"] = 0
            r["canary_cost_usd"] = 0.0
        elif spent + sized["cost_usd"] > group_cap + 1e-9:
            r["canary_refusal"] = "GROUP_COMBINED_CAP"
            r["canary_contracts"] = 0
            r["canary_cost_usd"] = 0.0
        else:
            r["canary_refusal"] = None
            r["canary_contracts"] = sized["contracts"]
            r["canary_cost_usd"] = sized["cost_usd"]
            group_spent[key] = spent + sized["cost_usd"]
        r["canary_kelly_fraction"] = CS.KELLY_FRACTION
        r["canary_market_cap_usd"] = CS.MARKET_CAP_USD
        r["canary_group_spent_usd"] = round(group_spent.get(key, spent), 4)
        out.append(r)
    return out
