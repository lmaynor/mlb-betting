"""Preview calibration check (MAK-05, owner-requested Nov 29).

The signal layer's biggest paper VALUE trade came from the preview
itself (BAL@HOU: our preview had the game a coin flip while Kalshi
priced Baltimore at 27/28c pregame). Before that class is trusted,
tabulate for all of today's games:

  our injury-adjusted preview P(home win)
  vs Kalshi's pregame ML mid for the home team (median over the last
  30 minutes before kickoff, from the measurement tape)
  vs DraftKings' de-vigged closing ML implied probability (scoreboard
  capture, witness only)

and report the disagreement distribution: median, p90, max, and how
many games sit more than 5c and more than 10c away from Kalshi. If the
preview routinely sits 10c+ away from liquid pregame prices, that is a
preview defect and the VALUE class's paper results carry it.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from .gate_a import MEAS_DIR, _load, _mid, ALIAS

ART = "/home/hatch/workspace/mlb-betting-live-sniper/nfl/live_sniper/artifacts"


def _devig(home_odds: str, away_odds: str) -> float | None:
    def imp(o):
        o = int(o)
        return (-o) / (-o + 100) if o < 0 else 100 / (o + 100)
    try:
        ph, pa = imp(home_odds), imp(away_odds)
    except Exception:
        return None
    return ph / (ph + pa)


def preview_calibration(meas_dir: str = MEAS_DIR) -> dict:
    previews = json.load(open(f"{ART}/previews_2026-11-29.json"))
    snaps = pd.DataFrame(_load("kalshi_snapshots.jsonl"))
    board = _load("espn_scoreboard.jsonl")
    snaps = snaps.sort_values("t")
    ml = snaps[snaps["series"] == "KXNFLGAME"]
    by_ev = {ev: g for ev, g in ml.groupby("ev")}

    # kickoff per game: first scoreboard row no longer 'pre'
    kickoff = {}
    for r in board:
        code = r.get("code")
        if code and r.get("state") != "pre" and code not in kickoff:
            kickoff[code] = r["t"]

    rows = []
    for p in previews:
        ev = p["event"]
        code = ev.replace("KXNFLGAME-26NOV29", "")
        home = p["home"]
        home_kalshi = ALIAS.get(home, home)
        prev = p["preview_injury_adjusted"]["wp_home"]
        prev_raw = p["preview_raw"]["wp_home"]
        g = by_ev.get(ev)
        k_mid = None
        if g is not None:
            tk = f"{ev}-{home_kalshi}"
            gg = g[g["tk"] == tk]
            ko = kickoff.get(code)
            if ko is not None and len(gg):
                win = gg[(gg["t"] >= ko - 1800) & (gg["t"] <= ko - 30)]
                mids = [m for m in (_mid(r) for _, r in win.iterrows())
                        if m is not None]
                if mids:
                    k_mid = float(np.median(mids))
        dk_p = None
        brows = [r for r in board if r.get("code") == code
                 and r.get("state") == "pre" and r.get("dk_ml")]
        if brows:
            last = brows[-1]
            try:
                dk_p = _devig(last["dk_ml"]["home"]["close"]["odds"],
                              last["dk_ml"]["away"]["close"]["odds"])
            except Exception:
                dk_p = None
        rows.append({
            "event": ev, "home": home, "away": p["away"],
            "preview_wp_home": round(float(prev), 4),
            "preview_raw_wp_home": round(float(prev_raw), 4),
            "kalshi_pregame_mid_home": None if k_mid is None
                else round(k_mid, 4),
            "dk_devig_home": None if dk_p is None else round(dk_p, 4),
            "diff_vs_kalshi_c": None if k_mid is None
                else round((prev - k_mid) * 100, 2),
            "diff_vs_dk_c": None if dk_p is None
                else round((prev - dk_p) * 100, 2),
            "kalshi_vs_dk_c": None if (k_mid is None or dk_p is None)
                else round((k_mid - dk_p) * 100, 2),
        })
    diffs = [abs(r["diff_vs_kalshi_c"]) for r in rows
             if r["diff_vs_kalshi_c"] is not None]
    dist = {
        "n_games": len(rows),
        "n_with_kalshi_price": len(diffs),
        "median_abs_diff_c": None if not diffs
            else round(float(np.median(diffs)), 2),
        "p90_abs_diff_c": None if not diffs
            else round(float(np.percentile(diffs, 90)), 2),
        "max_abs_diff_c": None if not diffs else round(max(diffs), 2),
        "n_over_5c": sum(1 for d in diffs if d > 5),
        "n_over_10c": sum(1 for d in diffs if d > 10),
    }
    return {"distribution": dist, "games": rows}


if __name__ == "__main__":
    res = preview_calibration()
    print(json.dumps(res, indent=1))
    json.dump(res, open(f"{ART}/preview_calibration_2026-11-29.json", "w"),
              indent=1)
