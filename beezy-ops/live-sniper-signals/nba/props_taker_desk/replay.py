#!/usr/bin/env python3
"""Validation replay of the taker desk over a past slate.

Why candlesticks: the desk's own pregame book tape only exists from
the night it launches, and the props poller's tape never captured
pregame KXNBAREB books for Nov 28/29 (in-play windows, one strike).
The Kalshi public candlesticks API is the only surviving record of
pregame prices. Replay semantics, stated plainly:
  - Decision book = the LAST hourly candle that closed before tip
    (yes_ask close = takeable price). Depth is not in candles, so
    depth is treated as sufficient and flagged depth_source=
    "candlestick_none"; sizes are therefore upper bounds.
  - Probabilities = the desk provider's output for the date (the
    frozen STACK+E model scored on the true next-day panel — the
    same numbers the shadow itself grades).
  - Witness = the BP panel's fair open prob repriced to the strike.
  - Fires are settled against actual rebounds from the boxscore
    asset. One decision per (player, strike, side) per slate: this
    is a per-slate cross-section, NOT a simulation of the live
    loop's repeated intraday evaluation.

Usage: replay.py --date 2026-11-28
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

DESK_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(DESK_DIR))
sys.path.insert(0, "/home/hatch/workspace/mlb-betting-modeling")

import desk_core  # noqa: E402
import witness as W  # noqa: E402
from modeling.build1 import rebounds_shadow as RS  # noqa: E402

UA = {"User-Agent": "Beezy Research (beezy.fyi; research@beezy.fyi)"}


def _f(x) -> float | None:
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    args = ap.parse_args()
    day = args.date
    probs_path = DESK_DIR / "probs" / f"probabilities_{day}.jsonl"
    prob_rows = [json.loads(l) for l in open(probs_path)]
    phi_table = RS.load_frozen_model_artifact(
        "/home/hatch/workspace/mlb-betting-modeling/docs/analysis/"
        "modeling_build1/rebounds_shadow_model_20261128.json")["phi_table"]

    # Tip times from the BP raw file (scheduled, UTC).
    raw = pd.read_parquet(DESK_DIR / "cache" / "bp_daily" / f"{day}.parquet")
    tips = (raw.drop_duplicates("event_id").set_index("event_id")["scheduled"]
            .astype(str).to_dict())

    # Outcomes: actual rebounds per ESPN player id for the slate's games.
    assets = RS.load_fresh_nba_outside_assets(refresh_current_season=False)
    pb = assets["player_boxscores"]
    game_ids = {int(r["game_id"]) for r in prob_rows if r.get("game_id")}
    pb_day = pb[pb["game_id"].isin(game_ids)]
    reb_col = "rebounds" if "rebounds" in pb_day.columns else None
    actual: dict[int, float] = {}
    if reb_col:
        for r in pb_day.itertuples(index=False):
            actual[int(r.athlete_id)] = float(getattr(r, reb_col))

    client = RS.KalshiPublicClient()  # default UA is the declared Beezy UA
    decisions: list[dict] = []
    unmatched_players: list[str] = []
    for event_ticker, grows in pd.DataFrame(prob_rows).groupby("kalshi_event"):
        game = str(grows.iloc[0]["away"]) + str(grows.iloc[0]["home"])
        try:
            markets = client.get_event_markets(event_ticker)
        except Exception as exc:
            print(f"event {event_ticker}: {type(exc).__name__} {exc}")
            continue
        tip_iso = tips.get(int(grows.iloc[0]["event_id"]))
        tip = datetime.fromisoformat(str(tip_iso).replace("Z", "+00:00"))
        if tip.tzinfo is None:
            tip = tip.replace(tzinfo=timezone.utc)
        start = tip - timedelta(hours=8)
        for _, prow in grows.iterrows():
            prow = prow.to_dict()
            p_mks = RS._match_player_markets(str(prow["player"]), markets)
            if not p_mks:
                unmatched_players.append(f"{game}:{prow['player']}")
                continue
            for mkt in p_mks:
                ticker = mkt["ticker"]
                strike = float(mkt["floor_strike"])
                candles = []
                try:
                    candles = client.get_candlesticks(
                        ticker, start_ts=int(start.timestamp()), end_ts=int(tip.timestamp()),
                        period_interval=60)
                except Exception as exc:
                    print(f"candles {ticker}: {type(exc).__name__} {exc}")
                pre = [c for c in candles if int(c.get("end_period_ts") or 0) <= int(tip.timestamp())]
                if not pre:
                    decisions.append({"ticker": ticker, "reason": "REPLAY_NO_CANDLES",
                                      "player": prow["player"], "game": game})
                    continue
                c = max(pre, key=lambda x: int(x.get("end_period_ts") or 0))
                ya = _f((c.get("yes_ask") or {}).get("close_dollars"))
                yb = _f((c.get("yes_bid") or {}).get("close_dollars"))
                if ya is None or yb is None:
                    decisions.append({"ticker": ticker, "reason": "REPLAY_NO_QUOTE",
                                      "player": prow["player"], "game": game})
                    continue
                p_mkt, wit = W.bp_open_witness(prow, strike, phi_table)
                act = actual.get(int(prow["native_id"]))
                for side in ("yes", "no"):
                    d = desk_core.evaluate_contract(
                        prob_row=prow, phi_table=phi_table, strike=strike, side=side,
                        yes_bid=yb, yes_ask=ya, depth_side=float("inf"), book_age_s=0.0,
                        p_mkt_over=p_mkt, witness_summary=wit)
                    d.update({
                        "mode": "replay_candlestick", "date": day, "ticker": ticker,
                        "game": game, "player": prow["player"],
                        "espn_player_id": prow["native_id"],
                        "open_line": prow["open_line"], "p_glm": prow["p_glm"],
                        "stack_e_fired": prow.get("stack_e_fired"),
                        "depth_source": "candlestick_none",
                        "candle_end_ts": int(c.get("end_period_ts") or 0),
                        "candle_age_s": int(tip.timestamp()) - int(c.get("end_period_ts") or 0),
                        "actual_rebounds": act,
                    })
                    decisions.append(d)
                time.sleep(0.25)

    # Faithfulness to the desk rule: the same group/day exposure caps
    # the live loop enforces, then settlement of the surviving fires.
    # NaN actuals (boxscore row present, rebounds cell empty) are NOT
    # graded as losses; they are counted separately as ungraded.
    desk_core.apply_exposure_caps(decisions)
    n_ungraded = 0
    for d in decisions:
        if d.get("reason") in ("FIRE", "FIRE_CAPPED_EXPOSURE"):
            act = d.get("actual_rebounds")
            if act is None or (isinstance(act, float) and math.isnan(act)):
                d["replay_pnl_usd"] = None
                d["replay_won"] = None
                n_ungraded += 1
                continue
            won = (act > d["strike"]) if d["side"] == "yes" else (act <= d["strike"])
            cost = d["size_usd"]
            d["replay_pnl_usd"] = round((d["size_contracts"] - cost) if won else -cost, 4)
            d["replay_won"] = bool(won)

    out_dir = DESK_DIR / "replay"
    out_dir.mkdir(exist_ok=True)
    out_path = out_dir / f"replay_decisions_{day}.jsonl"
    with open(out_path, "w") as f:
        for d in decisions:
            f.write(json.dumps(d) + "\n")
    fires = [d for d in decisions if d.get("reason") in ("FIRE", "FIRE_CAPPED_EXPOSURE")]
    graded = [d for d in fires if d.get("replay_pnl_usd") is not None]
    summary = {
        "date": day,
        "mode": "replay_candlestick",
        "n_prob_rows": len(prob_rows),
        "n_decisions": len(decisions),
        "n_fires": len(fires),
        "n_fires_graded": len(graded),
        "n_fires_ungraded_nan_actual": n_ungraded,
        "fire_stake_usd": round(sum(d["size_usd"] for d in fires), 2),
        "fire_pnl_usd": round(sum(d["replay_pnl_usd"] for d in graded), 2),
        "reason_counts": pd.Series([d.get("reason") for d in decisions]).value_counts().to_dict(),
        "unmatched_players": unmatched_players[:20],
        "caveats": [
            "Hourly candlestick closes, not the live book; depth unknown (sizes are upper bounds).",
            "One decision per (player, strike, side) at the last pregame candle close.",
            "Probabilities are the frozen model's next-day panel scores (hindsight-free inputs, post-hoc run).",
            "Small n: a single slate; fires are single-digit. Evidence, not a verdict.",
        ],
    }
    (out_dir / f"replay_summary_{day}.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
