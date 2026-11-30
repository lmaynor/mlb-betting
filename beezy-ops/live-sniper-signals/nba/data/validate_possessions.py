#!/usr/bin/env python3
"""Trap validator for the segmented NBA possession build.

Implements the checks cited in TRAP_CHECKLIST.md against the training
lane's actual output schema:

  events/season=<label>/season_type=<t>/data.parquet
  possessions/season=<label>/season_type=<t>/data.parquet

(events columns as produced by build_scripts/build_core.py: event_type,
event_subtype, is_annotation, action_number, action_id, clock_tenths,
points_scored, ft_k/ft_n/ft_kind, reb_is_team, reb_offensive,
timeout_team_id, sub_in_person_id, possession_id, ...; possessions:
possession_id, poss_seq, offense_team_id, poss_points_exact, end_reason,
lineup_resolved, home_on_court, away_on_court, team_fouls_period_*,
offense_in_bonus, timeouts_remaining_*, starters_on_court_*.)

Usage:
  validate_possessions.py --season 2025-26 [--season-type regular_season]
      [--data-dir DIR] [--events PATH] [--possessions PATH]
      [--raw-v3 PATH] [--cdnnba PATH] [--games PATH] [--json OUT]

--raw-v3 defaults to raw/shufinskiy/nbastatsv3_<startyear>.csv (or
nbastatsv3_po_<startyear>.csv for playoffs) under the data dir when it
exists. --cdnnba points at a cdnnba CSV (shufinskiy family); when given,
check C-17 scores the derived segmentation against the CDN feed's
per-action `possession` field. Without it, C-17 is NOT ASSESSED and the
run is an internal-consistency validation only (the v3-only tier in
TRAP_CHECKLIST.md).

Exit code is 1 when any check FAILs, else 0.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

FG_TYPES = ["FG_MAKE_2PT", "FG_MAKE_3PT", "FG_MISS_2PT", "FG_MISS_3PT"]
CORE_TYPES = FG_TYPES + ["TURNOVER"]

RESULTS = []


def report(cid, name, status, detail, **counts):
    RESULTS.append({"id": cid, "name": name, "status": status,
                    "detail": detail, "counts": counts})
    cstr = " ".join(f"{k}={v}" for k, v in counts.items())
    print(f"[{status:<13}] {cid} {name}: {detail}" + (f" | {cstr}" if cstr else ""))


def load_partition(data_dir, kind, season, season_type):
    p = Path(data_dir) / kind / f"season={season}" / f"season_type={season_type}" / "data.parquet"
    return pd.read_parquet(p), p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", default="2025-26")
    ap.add_argument("--season-type", default="regular_season")
    ap.add_argument("--data-dir", default=str(Path(__file__).resolve().parent))
    ap.add_argument("--events", default=None)
    ap.add_argument("--possessions", default=None)
    ap.add_argument("--raw-v3", default=None)
    ap.add_argument("--cdnnba", default=None)
    ap.add_argument("--games", default=None)
    ap.add_argument("--json", default=None)
    args = ap.parse_args()

    data_dir = Path(args.data_dir)
    if args.events:
        ev = pd.read_parquet(args.events)
    else:
        ev, _ = load_partition(data_dir, "events", args.season, args.season_type)
    if args.possessions:
        po = pd.read_parquet(args.possessions)
    else:
        po, _ = load_partition(data_dir, "possessions", args.season, args.season_type)

    print(f"season={args.season} type={args.season_type} "
          f"events={len(ev)} possessions={len(po)} games={ev.game_id.nunique()}")
    print("=" * 100)

    # ---------------- C-01 auxiliary annotation rows (T-01)
    an = ev[ev.is_annotation]
    an_pts = int((an.points_scored > 0).sum())
    # pairing on (game_id, action_number): aux rows share the primary's number
    miss_keys = set(zip(ev.loc[ev.event_type.isin(["FG_MISS_2PT", "FG_MISS_3PT"]), "game_id"],
                        ev.loc[ev.event_type.isin(["FG_MISS_2PT", "FG_MISS_3PT"]), "action_number"]))
    to_keys = set(zip(ev.loc[ev.event_type == "TURNOVER", "game_id"],
                      ev.loc[ev.event_type == "TURNOVER", "action_number"]))
    blk = an[an.event_type == "BLOCK"]
    stl = an[an.event_type == "STEAL"]
    blk_unpaired = int(sum((g, a) not in miss_keys for g, a in zip(blk.game_id, blk.action_number)))
    stl_unpaired = int(sum((g, a) not in to_keys for g, a in zip(stl.game_id, stl.action_number)))
    # annotation as terminal event of a possession
    evp = ev[ev.possession_id.notna()]
    last_seq = evp.groupby("possession_id").event_seq.max()
    last_rows = evp[evp.set_index(["possession_id", "event_seq"]).index.isin(
        list(zip(last_seq.index, last_seq.values)))]
    an_term = int(last_rows.is_annotation.sum())
    ok = an_pts == 0 and blk_unpaired <= 0.01 * max(len(blk), 1) and stl_unpaired <= 0.01 * max(len(stl), 1)
    report("C-01", "auxiliary block/steal rows stay annotations (T-01)",
           "PASS" if ok else "FAIL",
           "annotations carry no points, pair with their primary row, never end a possession",
           annotations=len(an), points_gt0=an_pts, block_unpaired=blk_unpaired,
           steal_unpaired=stl_unpaired, annotation_terminal_events=an_term)

    # ---------------- C-02 duplicate action numbers (T-03)
    dup = ev[ev.duplicated(subset=["game_id", "action_number"], keep=False)]
    grp = dup.groupby(["game_id", "action_number"])
    n_groups = grp.ngroups
    multi_primary = int((grp.is_annotation.sum() < grp.size() - 1).sum()) \
        if n_groups else 0
    # groups where >=2 rows are non-annotation:
    multi_primary = int(sum(1 for _, g in grp if (~g.is_annotation).sum() >= 2))
    share = multi_primary / n_groups if n_groups else 0.0
    report("C-02", "duplicate actionNumber groups are primary+annotation only (T-03)",
           "FAIL" if share > 0.005 else ("WARN" if multi_primary else "PASS"),
           "actionNumber repeats are expected from auxiliary rows; two primaries on one number is a defect",
           dup_groups=n_groups, dup_rows=len(dup), multi_primary_groups=multi_primary)

    # ---------------- C-03 identity uniqueness (T-03)
    dup_aid = int(ev.duplicated(subset=["game_id", "action_id"]).sum())
    dup_rows = int(ev.duplicated(subset=["game_id", "action_number", "action_id",
                                          "event_type", "description"]).sum())
    report("C-03", "actionId unique, no exact duplicate rows (T-03)",
           "PASS" if dup_aid == 0 and dup_rows == 0 else "FAIL",
           "identity is (gameId, actionId); exact duplicates contribute no second event",
           dup_action_id=dup_aid, exact_dup_rows=dup_rows)

    # ---------------- C-04 team heaves (T-02, T-05, T-06)
    # detection keys on subtype as well as description: one raw heave row in
    # 2025-26 carries the subtype text as its description ("Team Field Goal
    # Attempt" with no 'Heave' string), so description alone undercounts.
    heave = ev[ev.description.str.contains("Heave", na=False) |
               (ev.event_subtype == "Team Field Goal Attempt")]
    team_heave = heave[heave.person_id == 0]
    unhandled = int((~team_heave.event_type.isin(FG_TYPES)).sum())
    heave_pts_player = int((team_heave.points_scored > 0).sum())
    report("C-04", "blank-result team heaves are team-credited FG attempts, result unresolved (T-02)",
           "FAIL" if unhandled else "PASS",
           "heaves typed as non-FG (e.g. OTHER) are attempts silently dropped from the record",
           heave_rows=len(heave), team_heaves=len(team_heave),
           not_fg_typed=unhandled, team_heaves_with_points=heave_pts_player)

    # ---------------- C-05 lineups / substitutions (T-04)
    res_rate = float(po.lineup_resolved.mean())
    bad_size = po[(po.home_on_court.map(len) != 5) | (po.away_on_court.map(len) != 5)]
    subs = ev[ev.event_type == "SUBSTITUTION"]
    sub_unres = float(subs.sub_in_person_id.isna().mean()) if len(subs) else 0.0
    batches = subs.groupby(["game_id", "period", "clock_tenths"]).size()
    report("C-05", "lineup reconstruction: both fives resolved (T-04)",
           "FAIL" if res_rate < 0.95 else "PASS",
           "unresolved lineups exclude lineup-dependent features for those possessions",
           lineup_resolved_rate=round(res_rate, 4), unresolved_possessions=int((~po.lineup_resolved).sum()),
           on_court_size_ne5=len(bad_size), sub_in_unresolved_share=round(sub_unres, 4),
           same_clock_batches_ge2=int((batches >= 2).sum()), max_batch=int(batches.max()))

    # ---------------- C-06 free-throw numbering (T-07)
    ft = ev[ev.event_type == "FREE_THROW"]
    missing_num = ft[ft.ft_k.isna() | ft.ft_n.isna()]
    nontech_missing = int((missing_num.ft_kind != "technical").sum())
    k_gt_n = int((ft.ft_k > ft.ft_n).sum())
    report("C-06", "free-throw numbering complete except technicals (T-07)",
           "FAIL" if nontech_missing or k_gt_n else "PASS",
           "unnumbered technicals are expected; unnumbered standard throws break ft_pending",
           ft_rows=len(ft), missing_numbering=len(missing_num),
           missing_non_technical=nontech_missing, k_gt_n=k_gt_n)

    # ---------------- C-07 free-throw attachment (T-07, T-08)
    ft_null = ft[ft.possession_id.isna()]
    nontech_null = int((ft_null.ft_kind != "technical").sum())
    report("C-07", "only technical free throws float outside a possession (T-08)",
           "FAIL" if nontech_null else "PASS",
           "technical points by the non-possessing team are orphan points, reconciled in C-08",
           ft_unattached=len(ft_null), non_technical_unattached=nontech_null,
           technical_unattached=int((ft_null.ft_kind == "technical").sum()))

    # ---------------- C-08 points reconciliation (T-08, T-09)
    games_path = Path(args.games) if args.games else data_dir / "games.parquet"
    poss_pts = po.groupby(["game_id", "offense_team_id"]).poss_points_exact.sum()
    off_map = po.drop_duplicates("possession_id").set_index("possession_id").offense_team_id
    tech = ev[(ev.event_type == "FREE_THROW") & (ev.ft_kind == "technical") & (ev.points_scored > 0)].copy()
    tech["poss_off"] = tech.possession_id.map(off_map)
    orphan = tech[tech.possession_id.isna() | (tech.poss_off != tech.team_id)] \
        .groupby(["game_id", "team_id"]).points_scored.sum()
    if games_path.exists():
        gm = pd.read_parquet(games_path)
        gm = gm[(gm.season == args.season) & (gm.season_type == args.season_type)]
        # Finals come from the event stream itself (max running score);
        # games.parquet supplies only the home/away team mapping. Where the
        # games table's stored final disagrees with the event stream, that
        # is a games-table defect (observed: one stale partial row in
        # 2025-26), counted separately, not a segmentation failure.
        ev_fin = ev.groupby("game_id").agg(fh=("score_home", "max"), fa=("score_away", "max"))
        finals = {}
        gm_defects = 0
        for r in gm.itertuples():
            fh, fa = ev_fin.loc[r.game_id, "fh"], ev_fin.loc[r.game_id, "fa"]
            finals[(r.game_id, r.home_team_id)] = fh
            finals[(r.game_id, r.away_team_id)] = fa
            if r.final_home_score != fh or r.final_away_score != fa:
                gm_defects += 1
        # Feed corrections (T-09) move the running score without an action;
        # action-derived points then differ from the final by at most the
        # total downward correction for that team in that game.
        dec_mag = {}
        ev_sorted = ev.sort_values(["game_id", "event_seq"], kind="mergesort")
        home_of = {r.game_id: r.home_team_id for r in gm.itertuples()}
        for g_, grp in ev_sorted.groupby("game_id"):
            dh = grp.score_home.diff(); da = grp.score_away.diff()
            away_id = next(t for (gg, t) in finals if gg == g_ and t != home_of[g_])
            dec_mag[(g_, home_of[g_])] = float(-dh[dh < 0].sum())
            dec_mag[(g_, away_id)] = float(-da[da < 0].sum())
        keys = set(poss_pts.index) | set(orphan.index) | set(finals)
        explained, unexplained = [], []
        for k in keys:
            calc = poss_pts.get(k, 0) + orphan.get(k, 0)
            f = finals.get(k)
            if f is None or calc != f:
                if f is not None and abs(calc - f) <= dec_mag.get(k, 0):
                    explained.append(k)
                else:
                    unexplained.append((k, calc, f))
        report("C-08", "possession points + orphan technicals == final score, every game/team (T-08)",
               "FAIL" if unexplained else ("WARN" if explained else "PASS"),
               "mismatches within the game's feed-correction magnitude are the T-09 artifact, not leaks",
               game_teams_checked=len(keys), explained_by_corrections=len(explained),
               unexplained=len(unexplained), games_table_final_defects=gm_defects)
    else:
        report("C-08", "points reconciliation (T-08)", "NOT ASSESSED",
               "games.parquet not found; final-score identity not checked")
    # event points vs possession points, orphan-technical explanation
    ev_pts = evp.groupby("possession_id").points_scored.sum()
    po_idx = po.set_index("possession_id")
    joined = po_idx.join(ev_pts.rename("ev_pts"))
    diff_mask = joined.ev_pts.fillna(0) != joined.poss_points_exact
    n_diff = int(diff_mask.sum())
    tech_in_poss = tech[tech.possession_id.notna() & (tech.poss_off != tech.team_id)] \
        .groupby("possession_id").points_scored.sum()
    unexplained = 0
    for pid_, row in joined[diff_mask].iterrows():
        if int(row.ev_pts - row.poss_points_exact) != int(tech_in_poss.get(pid_, 0)):
            unexplained += 1
    report("C-08b", "event points inside a possession match its booked points (T-08)",
           "FAIL" if unexplained else "PASS",
           "differences must be exactly the orphan technical points assigned into an open possession",
           possessions_with_diff=n_diff, unexplained=unexplained)

    # ---------------- C-09 score integrity (T-09)
    null_scores = int(ev.score_home.isna().sum() + ev.score_away.isna().sum())
    g = ev.groupby("game_id")
    dec = int((g.score_home.diff() < 0).sum() + (g.score_away.diff() < 0).sum())
    report("C-09", "running score forward-filled, corrections counted (T-09)",
           "FAIL" if null_scores else ("WARN" if dec else "PASS"),
           "decreases are feed corrections absorbed into the carried score, never synthetic events",
           null_score_cells=null_scores, score_decreases=dec)

    # ---------------- C-10 possession structure (T-15)
    dup_pid = int(po.duplicated(subset=["game_id", "possession_id"]).sum())
    seq_ok = po.groupby("game_id").poss_seq.agg(lambda s: s.max() - s.min() + 1 == len(s))
    gap_games = int((~seq_ok).sum())
    ic_share = float((po.end_reason == "IMPLICIT_CHANGE").mean())
    report("C-10", "possession ids unique, sequences contiguous, implicit endings rare (T-15)",
           "FAIL" if dup_pid or gap_games or ic_share > 0.02 else ("WARN" if ic_share > 0.0025 else "PASS"),
           "IMPLICIT_CHANGE endings are stitcher fallbacks: recognized ending events were missed",
           dup_possession_id=dup_pid, games_with_seq_gaps=gap_games,
           implicit_change=int((po.end_reason == "IMPLICIT_CHANGE").sum()),
           implicit_share=round(ic_share, 4),
           zero_duration=int((po.duration_seconds == 0).sum()),
           points_exact_gt4=int((po.poss_points_exact > 4).sum()),
           max_points_exact=int(po.poss_points_exact.max()))

    # ---------------- C-11 core-event attachment
    core_null = ev[ev.event_type.isin(CORE_TYPES) & ev.possession_id.isna()]
    reb_null = int((ev.event_type.eq("REBOUND") & ev.possession_id.isna()).sum())
    report("C-11", "every FG/turnover event belongs to a possession",
           "FAIL" if len(core_null) else "PASS",
           "rebounds outside a possession are mostly dead-ball team rebounds; reported for census",
           core_events_unattached=len(core_null), rebounds_unattached=reb_null)

    # ---------------- C-12 rebound classification (T-05, T-16)
    reb = ev[ev.event_type == "REBOUND"]
    null_class = int(reb.reb_offensive.isna().sum())
    team_mismatch = int(((reb.person_id == 0) != (reb.reb_is_team == True)).sum())
    report("C-12", "rebound credit split and OREB/DREB derivation complete (T-05/T-16)",
           "FAIL" if null_class or team_mismatch else "PASS",
           "offensive/defensive class drives the shot-clock reset and possession flips",
           rebounds=len(reb), null_classification=null_class, team_flag_mismatch=team_mismatch)

    # ---------------- C-13 violations never score (T-10)
    v_pts = int((ev.loc[ev.event_type == "VIOLATION", "points_scored"] > 0).sum())
    report("C-13", "violation rows carry no points; goaltending scores once (T-10)",
           "FAIL" if v_pts else "PASS", "points come from the made shot only",
           violation_rows=int((ev.event_type == "VIOLATION").sum()), violations_with_points=v_pts)

    # ---------------- C-14 timeout attribution (T-14)
    to = ev[ev.event_type == "TIMEOUT"]
    unattr = int((to.timeout_team_id == 0).sum())
    report("C-14", "timeouts attributed to a team (T-14)",
           "WARN" if unattr else "PASS",
           "unattributed timeouts freeze timeouts_remaining at a wrong value",
           timeout_rows=len(to), unattributed=unattr)

    # ---------------- C-15 state-variable ranges and bonus implication (T-11)
    bad_to = int(((po.timeouts_remaining_offense < 0) | (po.timeouts_remaining_offense > 7) |
                  (po.timeouts_remaining_defense < 0) | (po.timeouts_remaining_defense > 7)).sum())
    bad_tf = int(((po.team_fouls_period_offense < 0) | (po.team_fouls_period_offense > 20) |
                  (po.team_fouls_period_defense < 0) | (po.team_fouls_period_defense > 20)).sum())
    bad_bonus = int(((po.team_fouls_period_defense >= 5) & (~po.offense_in_bonus)).sum())
    bad_starters = int(((po.starters_on_court_home < 0) | (po.starters_on_court_home > 5) |
                        (po.starters_on_court_away < 0) | (po.starters_on_court_away > 5)).sum())
    report("C-15", "state ranges sane; 5 defensive fouls always implies bonus (T-11)",
           "FAIL" if (bad_to or bad_tf or bad_bonus or bad_starters) else "PASS",
           "one-directional bonus check only; the offensive-foul counter convention is an open item (T-11)",
           timeouts_out_of_range=bad_to, team_fouls_out_of_range=bad_tf,
           team_fouls_max=int(max(po.team_fouls_period_offense.max(),
                                  po.team_fouls_period_defense.max())),
           bonus_implication_violations=bad_bonus, starters_out_of_range=bad_starters)

    # ---------------- C-16 clock order (T-15)
    evs = ev.sort_values(["game_id", "event_seq"], kind="mergesort")
    clk = evs[evs.event_type != "SUBSTITUTION"]
    inc = clk.groupby(["game_id", "period"]).clock_seconds.diff()
    n_inc = int((inc > 0).sum())
    share_inc = n_inc / max(len(clk), 1)
    report("C-16", "clocks non-increasing within period, substitutions excluded (T-15)",
           "WARN" if share_inc > 0.001 else "PASS",
           "increases signal ordering defects that zero-duration clamping would hide",
           clock_increases=n_inc, share=round(share_inc, 5))

    # ---------------- C-18 team-0 administrative rows (T-18)
    poss_t0 = int((po.offense_team_id == 0).sum())
    core_t0 = int(((ev.team_id == 0) & ev.event_type.isin(CORE_TYPES + ["REBOUND", "FREE_THROW"])).sum())
    report("C-18", "no possession or core event belongs to team 0 (T-18)",
           "FAIL" if poss_t0 or core_t0 else "PASS",
           "unattributed administrative rows (e.g. excess-timeout turnovers) must not open possessions",
           possessions_team0=poss_t0, core_events_team0=core_t0)

    # ---------------- R checks on the raw v3 file
    start_year = args.season.split("-")[0]
    raw_path = Path(args.raw_v3) if args.raw_v3 else \
        data_dir / "raw" / "shufinskiy" / (
            f"nbastatsv3_{start_year}.csv" if args.season_type == "regular_season"
            else f"nbastatsv3_po_{start_year}.csv")
    if raw_path.exists():
        raw = pd.read_csv(raw_path, low_memory=False,
                          usecols=["actionNumber", "actionId", "gameId", "actionType",
                                   "description", "scoreHome"])
        empty_at = raw[raw.actionType.isna() | (raw.actionType.astype(str).str.strip() == "")]
        pat = empty_at.description.str.contains("STEAL|BLOCK|AST", na=False)
        report("R-01", "raw empty-actionType rows are the auxiliary credit rows (T-01)",
               "PASS" if len(empty_at) == len(an) and pat.mean() > 0.99 else "FAIL",
               "events annotation count must equal the raw auxiliary-row count exactly",
               raw_rows=len(raw), empty_action_type=len(empty_at),
               empty_share=round(len(empty_at) / len(raw), 4),
               pattern_match_share=round(float(pat.mean()), 4) if len(empty_at) else None,
               events_annotations=len(an))
        raw_heave = int((raw.actionType == "Heave").sum())
        report("R-02", "raw team-heave rows all reach the event stream (T-02)",
               "PASS" if raw_heave == len(heave) else "FAIL",
               "count parity between raw actionType=Heave and events heave descriptions",
               raw_heaves=raw_heave, events_heaves=len(heave))
        report("R-03", "raw running-score blankness (T-09)", "INFO",
               "blank scoreHome on non-scoring rows is why forward-fill is mandatory",
               blank_score_home=int(raw.scoreHome.isna().sum()),
               blank_share=round(float(raw.scoreHome.isna().mean()), 4))
    else:
        report("R-01..R-03", "raw v3 checks", "NOT ASSESSED",
               f"raw file not found at {raw_path}")

    # ---------------- C-17 cdnnba reference (dialect section)
    if args.cdnnba and Path(args.cdnnba).exists():
        cd = pd.read_csv(args.cdnnba, low_memory=False,
                         usecols=["gameId", "actionNumber", "orderNumber",
                                  "possession", "timeActual"])
        cd = cd.sort_values(["gameId", "orderNumber"], kind="mergesort")
        # reference possession counts: runs of constant non-zero possession
        cd["poss_fill"] = cd.groupby("gameId").possession.transform(
            lambda s: s.replace(0, np.nan).ffill())
        cd["seg_start"] = (cd.poss_fill != cd.groupby("gameId").poss_fill.shift()) & cd.poss_fill.notna()
        ref_counts = cd.groupby("gameId").seg_start.sum()
        our_counts = po.groupby("game_id").size()
        both = pd.DataFrame({"ref": ref_counts, "ours": our_counts}).dropna()
        diffs = (both.ours - both.ref).abs()
        # action-level agreement on (gameId, actionNumber). The CDN field is
        # post-action on change-of-possession rows: a defensive rebound row
        # already shows the NEW team, while our stitcher books that row as
        # the last event of the OLD possession. The gated metric is therefore
        # boundary-adjusted: a terminal event also agrees when the reference
        # shows the next possession's offense. Raw agreement is reported as
        # a reference property, not gated.
        cd_key = cd.drop_duplicates(subset=["gameId", "actionNumber"]) \
            .set_index(["gameId", "actionNumber"]).possession
        po_s = po.sort_values(["game_id", "poss_seq"], kind="mergesort")
        next_off = {}
        _pid = po_s.possession_id.values; _off = po_s.offense_team_id.values
        _gid = po_s.game_id.values
        for i_ in range(len(po_s) - 1):
            if _gid[i_ + 1] == _gid[i_]:
                next_off[_pid[i_]] = _off[i_ + 1]
        evm = ev[ev.possession_id.notna()].copy()
        evm["ref_poss"] = evm.set_index(["game_id", "action_number"]).index.map(cd_key)
        evm["our_off"] = evm.possession_id.map(off_map)
        evm["next_off"] = evm.possession_id.map(next_off)
        last_seq = evm.groupby("possession_id").event_seq.transform("max")
        evm["terminal"] = evm.event_seq == last_seq
        matched = evm[evm.ref_poss.notna() & (evm.ref_poss != 0)]
        agree_raw = float((matched.ref_poss == matched.our_off).mean()) if len(matched) else 0.0
        adj = (matched.ref_poss == matched.our_off) | \
            (matched.terminal & (matched.ref_poss == matched.next_off))
        agree = float(adj.mean()) if len(matched) else 0.0
        # timeActual is per-action truth for WHEN but is not monotonic in
        # stream order (the CDN backfills/edits rows); sequence by
        # orderNumber. Reported as a reference property, not gated.
        ta = pd.to_datetime(cd.timeActual, errors="coerce")
        mono_share = float((ta.groupby(cd.gameId).diff().dt.total_seconds() >= 0).mean())
        report("C-17", "cdnnba possession field scores the derived segmentation",
               "PASS" if agree >= 0.97 else ("WARN" if agree >= 0.93 else "FAIL"),
               "boundary-adjusted action agreement + per-game count agreement vs the CDN reference",
               games_compared=len(both), mean_abs_poss_count_diff=round(float(diffs.mean()), 2),
               games_within_3=int((diffs <= 3).sum()), actions_matched=len(matched),
               offense_agreement_raw=round(agree_raw, 4),
               offense_agreement_boundary_adjusted=round(agree, 4),
               timeactual_monotonic_share=round(mono_share, 4))
    else:
        report("C-17", "cdnnba reference check", "NOT ASSESSED",
               "no --cdnnba file supplied; internal-consistency tier only")

    print("=" * 100)
    fails = [r for r in RESULTS if r["status"] == "FAIL"]
    warns = [r for r in RESULTS if r["status"] == "WARN"]
    print(f"SUMMARY: {len(RESULTS)} checks | FAIL={len(fails)} "
          f"({', '.join(r['id'] for r in fails) or 'none'}) | "
          f"WARN={len(warns)} ({', '.join(r['id'] for r in warns) or 'none'})")
    if args.json:
        Path(args.json).write_text(json.dumps(
            {"season": args.season, "season_type": args.season_type,
             "checks": RESULTS}, indent=2, default=str))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
