#!/usr/bin/env python
"""RES-12 RUN 2 -- capability-mask census over the banked EVSweep archive population.

Measurement only. Reads EVSweep/{nba,nhl,nfl}_props/archive/{CT game day}.json
(game days <= 2026-11-17) from gs://concrete-crow-445205-m4-mlb-data via
`gcloud storage cp` (never gsutil), applies ev/capability_mask.apply_capability_mask
(Over side, as the mask is designed) to every clean row, and writes:
  census_summary.json, per_row_results.csv, breakdown_by_sport_stat.csv

Mask input sourcing (see memo for full table):
  p_model     = row.p_over_model (production model P(over); NHL saves rows carry the
                hardened/centered+calibrated value, raw in saves_p_model_raw)
  q_book      = raw vig-inclusive implied prob of row.best_over_odds (American)
  sport/stat  = row.sport / row.stat, stat names normalised to mask vocabulary
  line        = row.line ; main_line = row.line (archive rows are main-line only;
                consensus_line == line on every sampled row) -> is_alt never engages
  features    = {} except NHL saves (rotowire/espn confirmation stamps banked on the row)
                and NHL on_pp1 from pp_unit. All other gate features are NOT banked in
                the archive, so the mask's own defaults apply (documented per row via
                the default_driven flag for the reason codes that hinge on them).
  history     = None -> Stage 1 never engages (archive carries only aggregate form:
                l5/l10 hit rates, szn_avg, avg_l10, n_games; no per-player game-log
                value list, no minutes history). Stage 1 NOT exercised.
  p_peer_med  = row.p_cons_w_over (sharp-weighted median of per-book devigged fairs)
                when present, else row.p_over_market (unweighted median devigged
                P(over), per ev/daily_projections.py header). None when both missing.
  n_peer_books= row.n_cons_w when p_cons_w_over used, else row.n_books
  has_sharp_peer = (row.n_sharp or 0) >= 1 ; sharp_books=[row.p_sharp_ref_book] if set
  disp        = row.cons_disp (stored on the decision; not used in mask logic)
"""
import csv, json, os, subprocess, sys, tempfile
from collections import Counter, defaultdict

sys.path.insert(0, os.path.expanduser("~/workspace/mlb-betting-fixes"))
from ev.capability_mask import apply_capability_mask  # noqa: E402

BUCKET = "gs://concrete-crow-445205-m4-mlb-data"
GCLOUD = os.path.expanduser("~/google-cloud-sdk/bin/gcloud")
DAY_MAX = "2026-11-17"
SPORTS = {"nba": "nba_props", "nhl": "nhl_props", "nfl": "nfl_props"}
OUT = os.path.dirname(os.path.abspath(__file__))

STAT_MAP = {
    ("nfl", "rush_attempts"): "rush_att",
    ("nfl", "pass_completions"): "pass_comp",
    ("nfl", "pass_attempts"): "pass_att",
}
# Reason codes whose outcome hinges on a gate feature that is NOT banked in the
# archive (the mask evaluated its built-in default instead of evidence).
DEFAULT_DRIVEN = {
    "NBA_INTERIOR_BIG_ALT",      # fg3a_per_fga defaulted 0.0 (< 0.20)
    "NBA_POINTS_ALT_GATE",       # fg3a_per_fga / vacated_usage_share defaulted
    "NBA_ASSISTS_STANDALONE_BLOCK",  # starter_out / potential_ast_l5 defaulted
    "NFL_REC_ALT_GATE",          # target_share / adot / gap defaulted
    "NFL_RUSH_ALT_GATE",         # breakaway_pct defaulted
    "NHL_SOG_ALT_GATE",          # icf_implied_sog_l5 / realized_sog_l5 defaulted
    "NHL_2PLUS_GOALS_GATE",      # ixg gap defaulted (on_pp1 banked, ixg not)
}
STAGE3_CODES = {"DAMPER_VETO_UPPER_DIVERGENCE", "DAMPER_VETO_PEER_CORROBORATION", "DAMPER_PASSED"}


def am_to_prob(o):
    o = float(o)
    return (-o) / (-o + 100.0) if o < 0 else 100.0 / (o + 100.0)


def gcloud_ls(prefix):
    r = subprocess.run([GCLOUD, "storage", "ls", prefix], capture_output=True, text=True, timeout=120)
    return [ln.strip() for ln in r.stdout.splitlines() if ln.strip().endswith(".json")]


def main():
    env = dict(os.environ)
    env.setdefault("GOOGLE_APPLICATION_CREDENTIALS",
                   os.path.expanduser("~/.config/gcloud/legacy_credentials/lmaynor21@gmail.com/adc.json"))
    rows_out, summary = [], {}
    excl = Counter(); files_used = {}
    with tempfile.TemporaryDirectory() as td:
        for sport, pref in SPORTS.items():
            keys = sorted(gcloud_ls(f"{BUCKET}/EVSweep/{pref}/archive/"))
            days = [k.rsplit("/", 1)[-1][:-5] for k in keys if k.rsplit("/", 1)[-1][:-5] <= DAY_MAX]
            files_used[sport] = days
            for day in days:
                dst = os.path.join(td, f"{sport}_{day}.json")
                subprocess.run([GCLOUD, "storage", "cp", f"{BUCKET}/EVSweep/{pref}/archive/{day}.json", dst],
                               capture_output=True, text=True, timeout=300, env=env, check=True)
                arch = json.load(open(dst))
                for r in (arch.get("rows") or {}).values():
                    base = {"sport": sport, "day": day, "player": r.get("player"),
                            "stat_raw": r.get("stat")}
                    if not r.get("has_line") or r.get("line") is None:
                        excl["no_line"] += 1; continue
                    if r.get("p_over_model") is None:
                        excl["no_p_over_model"] += 1; continue
                    if r.get("best_over_odds") is None:
                        excl["no_best_over_odds"] += 1; continue
                    stat = STAT_MAP.get((sport, r.get("stat")), r.get("stat"))
                    p_model = float(r["p_over_model"]); line = float(r["line"])
                    q_book = am_to_prob(r["best_over_odds"])
                    feats = {}
                    if sport == "nhl" and stat == "saves":
                        feats["rotowire_confirmed"] = bool(r.get("saves_starter_rotowire_confirmed"))
                        feats["espn_confirmed"] = (
                            r.get("saves_starter_second_source") == "espn"
                            and r.get("saves_starter_second_status") not in (None, "unconfirmed_stub"))
                    if sport == "nhl":
                        feats["on_pp1"] = str(r.get("pp_unit") or "").upper() in ("PP1", "1")
                    peer_src = None
                    if r.get("p_cons_w_over") is not None:
                        p_peer, n_peer, peer_src = float(r["p_cons_w_over"]), int(r.get("n_cons_w") or 0), "p_cons_w_over"
                    elif r.get("p_over_market") is not None:
                        p_peer, n_peer, peer_src = float(r["p_over_market"]), int(r.get("n_books") or 0), "p_over_market"
                    else:
                        p_peer, n_peer = None, 0
                    sharp = [r["p_sharp_ref_book"]] if r.get("p_sharp_ref_book") else None
                    dec = apply_capability_mask(
                        p_model=p_model, q_book=q_book, sport=sport, stat=stat, line=line,
                        main_line=line, features=feats, history_values=None,
                        p_peer_med=p_peer, n_peer_books=n_peer, sharp_books=sharp,
                        has_sharp_peer=(r.get("n_sharp") or 0) >= 1,
                        disp=r.get("cons_disp"))
                    if dec.reason_code == "CAPABILITY_CEILING_ZERO":
                        stage = "stage1_veto"
                    elif dec.reason_code in STAGE3_CODES:
                        stage = "stage3_veto" if dec.routing == "ROUTE_TO_NO_TAKER" else "stage3_damped_pass"
                    elif dec.reason_code == "ARCHETYPE_PASSED":
                        stage = "clean_pass_stage3_not_engaged"
                    else:
                        stage = "stage2_routing"
                    rows_out.append({**base, "stat": stat, "line": line,
                        "p_model": p_model, "q_book": round(q_book, 4),
                        "pop_delta": round(p_model - q_book, 4),
                        "peer_src": peer_src, "p_peer_med": p_peer, "n_peer_books": n_peer,
                        "routing": dec.routing, "reason_code": dec.reason_code, "stage": stage,
                        "p_over_masked": dec.p_over_masked,
                        "damped": bool(stage == "stage3_damped_pass" and dec.p_over_masked < p_model - 1e-12),
                        "default_driven": dec.reason_code in DEFAULT_DRIVEN})
    n = len(rows_out)
    stages = Counter(r["stage"] for r in rows_out)
    routings = Counter(r["routing"] for r in rows_out)
    reasons = Counter(r["reason_code"] for r in rows_out)
    s2_in = n  # stage 1 not exercised: every row reaches stage 2
    s2_survive = sum(1 for r in rows_out if r["stage"] not in ("stage2_routing",))
    s3_engaged = sum(1 for r in rows_out if r["stage"] in ("stage3_veto", "stage3_damped_pass"))
    summary = {
        "population": {"source": "EVSweep/{nba,nhl,nfl}_props/archive/{day}.json",
                       "bucket": BUCKET, "day_max_inclusive": DAY_MAX, "files": files_used,
                       "excluded_rows": dict(excl)},
        "rows_in_clean": n,
        "stage_funnel": {
            "stage1": {"exercised": False, "vetoed": 0,
                       "note": "history_values=None for all rows: archive has no per-player game-log history"},
            "stage2": {"rows_in": s2_in, "routed_away": s2_in - s2_survive, "surviving": s2_survive},
            "stage3": {"engaged_rows": s3_engaged, "vetoed": stages.get("stage3_veto", 0),
                       "damped_pass": stages.get("stage3_damped_pass", 0),
                       "damped_strictly": sum(1 for r in rows_out if r["damped"]),
                       "not_engaged_pass": stages.get("clean_pass_stage3_not_engaged", 0)}},
        "stage_counts": dict(stages), "routing_distribution": dict(routings),
        "reason_codes": dict(reasons.most_common()),
        "default_driven_stage2": sum(1 for r in rows_out if r["default_driven"]),
        "by_sport": {}, "by_sport_stat": {}}
    bs = defaultdict(Counter); bss = defaultdict(Counter)
    for r in rows_out:
        bs[r["sport"]][r["routing"]] += 1; bs[r["sport"]]["_n"] += 1
        bss[f'{r["sport"]}/{r["stat"]}'][r["routing"]] += 1; bss[f'{r["sport"]}/{r["stat"]}']["_n"] += 1
    summary["by_sport"] = {k: dict(v) for k, v in sorted(bs.items())}
    summary["by_sport_stat"] = {k: dict(v) for k, v in sorted(bss.items())}
    with open(os.path.join(OUT, "census_summary.json"), "w") as f:
        json.dump(summary, f, indent=1)
    with open(os.path.join(OUT, "per_row_results.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows_out[0].keys())); w.writeheader(); w.writerows(rows_out)
    with open(os.path.join(OUT, "breakdown_by_sport_stat.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["sport_stat", "n", "OVER_ELIGIBLE", "ROUTE_TO_NO_TAKER", "SGP_PROXY_ONLY", "CONSENSUS_OUTLIER_ONLY"])
        for k, v in summary["by_sport_stat"].items():
            w.writerow([k, v["_n"], v.get("OVER_ELIGIBLE", 0), v.get("ROUTE_TO_NO_TAKER", 0),
                        v.get("SGP_PROXY_ONLY", 0), v.get("CONSENSUS_OUTLIER_ONLY", 0)])
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
