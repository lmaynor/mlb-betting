#!/usr/bin/env python3
"""BNK-18: bank NHL on-ice advanced stats from MoneyPuck season-summary CSVs.

Downloads skaters/lines/teams season summaries for 2023, 2024, 2025
(season start years; 2025 = 2025-26 in progress) and builds:
  - player_onice.csv        one row per player-season-situation
  - player_strength_toi.csv wide EV(5on5)/PP(5on4)/PK(4on5)/other TOI splits
  - linemates.csv           top-5 linemates by shared 5on5 TOI + WOWY splits
  - lines_banked.csv        forward lines + defense pairings, ids parsed

Idempotent: existing non-empty raw downloads are reused. Polite volume:
one request per file with a 2s sleep. Declared UA per workspace rule.

Natural Stat Trick is NOT pulled: its report pages return Cloudflare 403
("Attention Required") from this egress for both the declared UA and a
plain named UA (probed 2026-12-02, two requests total, then stopped).
"""
import csv
import os
import time
import urllib.request
from collections import defaultdict

BASE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(BASE, "raw")
UA = "Beezy Research (beezy.fyi; research@beezy.fyi)"
SEASONS = [2023, 2024, 2025]
FILES = ["skaters", "lines", "teams"]
MP = "https://moneypuck.com/moneypuck/playerData/seasonSummary/{s}/regular/{f}.csv"


def fetch(season, kind):
    path = os.path.join(RAW, f"mp_{kind}_{season}.csv")
    if os.path.exists(path) and os.path.getsize(path) > 10000:
        print(f"reuse {path}")
        return path
    url = MP.format(s=season, f=kind)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = r.read()
    with open(path, "wb") as fh:
        fh.write(data)
    print(f"fetched {url} -> {len(data)} bytes")
    time.sleep(2)
    return path


def load(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


def pct(f_, a_):
    return round(f_ / (f_ + a_), 4) if (f_ + a_) > 0 else ""


def season_label(s):
    return f"{s}-{str(s + 1)[-2:]}"


def build_onice(skaters_by_season):
    rows = []
    for s, skaters in skaters_by_season.items():
        for r in skaters:
            oz = fnum(r["I_F_oZoneShiftStarts"])
            dz = fnum(r["I_F_dZoneShiftStarts"])
            nz = fnum(r["I_F_neutralZoneShiftStarts"])
            rows.append({
                "player_id": int(float(r["playerId"])),
                "season": season_label(s),
                "season_start": s,
                "name": r["name"],
                "team": r["team"],
                "position": r["position"],
                "situation": r["situation"],
                "games_played": int(float(r["games_played"])),
                "toi_sec": fnum(r["icetime"]),
                "shifts": int(float(r["shifts"])),
                "cf_pct": r["onIce_corsiPercentage"],
                "ff_pct": r["onIce_fenwickPercentage"],
                "xgf_pct": r["onIce_xGoalsPercentage"],
                "off_ice_xgf_pct": r["offIce_xGoalsPercentage"],
                "cf_pct_score_adj": pct(fnum(r["OnIce_F_scoreAdjustedShotsAttempts"]),
                                        fnum(r["OnIce_A_scoreAdjustedShotsAttempts"])),
                "ff_pct_score_adj": pct(fnum(r["OnIce_F_scoreAdjustedUnblockedShotAttempts"]),
                                        fnum(r["OnIce_A_scoreAdjustedUnblockedShotAttempts"])),
                "xgf_pct_adj": pct(fnum(r["OnIce_F_flurryScoreVenueAdjustedxGoals"]),
                                   fnum(r["OnIce_A_flurryScoreVenueAdjustedxGoals"])),
                "shot_attempts_for": fnum(r["OnIce_F_shotAttempts"]),
                "shot_attempts_against": fnum(r["OnIce_A_shotAttempts"]),
                "xg_for": fnum(r["OnIce_F_xGoals"]),
                "xg_against": fnum(r["OnIce_A_xGoals"]),
                "hd_shots_for": fnum(r["OnIce_F_highDangerShots"]),
                "hd_shots_against": fnum(r["OnIce_A_highDangerShots"]),
                "hd_xg_for": fnum(r["OnIce_F_highDangerxGoals"]),
                "hd_xg_against": fnum(r["OnIce_A_highDangerxGoals"]),
                "hd_goals_for": fnum(r["OnIce_F_highDangerGoals"]),
                "hd_goals_against": fnum(r["OnIce_A_highDangerGoals"]),
                "oz_shift_starts": oz,
                "dz_shift_starts": dz,
                "nz_shift_starts": nz,
                "oz_start_pct": pct(oz, dz),
            })
    return rows


def build_strength_toi(onice):
    by = {}
    for r in onice:
        key = (r["player_id"], r["season_start"])
        if key not in by:
            by[key] = {"player_id": r["player_id"], "season": r["season"],
                       "season_start": r["season_start"], "name": r["name"],
                       "team": r["team"], "position": r["position"],
                       "games_played": r["games_played"]}
        by[key][f"toi_{r['situation']}_sec"] = r["toi_sec"]
    out = []
    for v in by.values():
        ev = v.get("toi_5on5_sec", 0.0)
        pp = v.get("toi_5on4_sec", 0.0)
        pk = v.get("toi_4on5_sec", 0.0)
        oth = v.get("toi_other_sec", 0.0)
        tot = v.get("toi_all_sec", ev + pp + pk + oth)
        v["toi_ev_5on5_sec"] = ev
        v["toi_pp_5on4_sec"] = pp
        v["toi_pk_4on5_sec"] = pk
        v["toi_other_sec"] = oth
        v["toi_all_sec"] = tot
        v["pp_share"] = round(pp / tot, 4) if tot else ""
        v["pk_share"] = round(pk / tot, 4) if tot else ""
        v["ev_share"] = round(ev / tot, 4) if tot else ""
        for k in [k for k in list(v) if k.startswith("toi_5on") or k.startswith("toi_4on")]:
            del v[k]
        out.append(v)
    return out


def parse_line_ids(line_id, n_members):
    return [int(line_id[i * 7:(i + 1) * 7]) for i in range(n_members)]


def build_lines_and_linemates(lines_by_season, skaters_by_season):
    lines_out = []
    mates = []
    for s, lines in lines_by_season.items():
        # player 5on5 on-ice totals for WOWY "without" derivation
        totals = {}
        for r in skaters_by_season[s]:
            if r["situation"] == "5on5":
                totals[int(float(r["playerId"]))] = {
                    "name": r["name"], "team": r["team"], "position": r["position"],
                    "toi": fnum(r["icetime"]),
                    "cf": fnum(r["OnIce_F_shotAttempts"]), "ca": fnum(r["OnIce_A_shotAttempts"]),
                    "xff": fnum(r["OnIce_F_flurryScoreVenueAdjustedxGoals"]),
                    "xfa": fnum(r["OnIce_A_flurryScoreVenueAdjustedxGoals"]),
                }
        pair_toi = defaultdict(float)
        pair_counts = defaultdict(lambda: [0.0] * 6)  # cf, ca, xff, xfa, toi, games
        for r in lines:
            # member count comes from the lineId (7 digits per NHL player id);
            # the name string cannot be split on "-" because surnames like
            # Nugent-Hopkins contain hyphens.
            ids = parse_line_ids(r["lineId"], len(r["lineId"]) // 7)
            toi = fnum(r["icetime"])
            lines_out.append({
                "season": season_label(s), "season_start": s, "team": r["team"],
                "kind": r["position"], "situation": r["situation"],
                "player_ids": ";".join(str(i) for i in ids), "names": r["name"],
                "games_played": int(float(r["games_played"])), "toi_sec": toi,
                "xg_pct": r["xGoalsPercentage"], "cf_pct": r["corsiPercentage"],
                "ff_pct": r["fenwickPercentage"],
                "xg_for": fnum(r["flurryScoreVenueAdjustedxGoalsFor"]),
                "xg_against": fnum(r["flurryScoreVenueAdjustedxGoalsAgainst"]),
            })
            for i in range(len(ids)):
                for j in range(len(ids)):
                    if i == j:
                        continue
                    pair_toi[(ids[i], ids[j])] += toi
                    c = pair_counts[(ids[i], ids[j])]
                    c[0] += fnum(r["shotAttemptsFor"])
                    c[1] += fnum(r["shotAttemptsAgainst"])
                    c[2] += fnum(r["flurryScoreVenueAdjustedxGoalsFor"])
                    c[3] += fnum(r["flurryScoreVenueAdjustedxGoalsAgainst"])
                    c[4] += toi
        by_player = defaultdict(list)
        for (x, y), toi in pair_toi.items():
            by_player[x].append((y, toi))
        for x, lst in by_player.items():
            if x not in totals:
                continue
            t = totals[x]
            lst.sort(key=lambda z: -z[1])
            covered = sum(toi for _, toi in lst[:999])
            for rank, (y, toi) in enumerate(lst[:5], 1):
                c = pair_counts[(x, y)]
                w_cf, w_ca, w_xf, w_xa = c[0], c[1], c[2], c[3]
                mates.append({
                    "player_id": x, "season": season_label(s), "season_start": s,
                    "name": t["name"], "team": t["team"], "position": t["position"],
                    "mate_rank": rank,
                    "mate_player_id": y,
                    "mate_name": totals.get(y, {}).get("name", ""),
                    "shared_toi_sec": round(toi, 1),
                    "shared_toi_share_of_5on5": round(toi / t["toi"], 4) if t["toi"] else "",
                    "with_cf_pct": pct(w_cf, w_ca),
                    "with_xgf_pct_adj": pct(w_xf, w_xa),
                    "without_cf_pct": pct(t["cf"] - w_cf, t["ca"] - w_ca),
                    "without_xgf_pct_adj": pct(t["xff"] - w_xf, t["xfa"] - w_xa),
                    "player_5on5_toi_sec": t["toi"],
                    "player_5on5_toi_covered_by_listed_combos_share":
                        round(min(covered, t["toi"]) / t["toi"], 4) if t["toi"] else "",
                })
    return lines_out, mates


def write_csv(path, rows):
    if not rows:
        print("no rows for", path)
        return
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {path}: {len(rows)} rows")


def main():
    os.makedirs(RAW, exist_ok=True)
    skaters_by, lines_by = {}, {}
    for s in SEASONS:
        for kind in FILES:
            path = fetch(s, kind)
            if kind == "skaters":
                skaters_by[s] = load(path)
            elif kind == "lines":
                lines_by[s] = load(path)
    onice = build_onice(skaters_by)
    write_csv(os.path.join(BASE, "player_onice.csv"), onice)
    write_csv(os.path.join(BASE, "player_strength_toi.csv"), build_strength_toi(onice))
    lines_out, mates = build_lines_and_linemates(lines_by, skaters_by)
    write_csv(os.path.join(BASE, "lines_banked.csv"), lines_out)
    write_csv(os.path.join(BASE, "linemates.csv"), mates)


if __name__ == "__main__":
    main()
