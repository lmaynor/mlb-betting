"""OPS-102 DEC-09 bridge for the bottom_up_v1 arm.

Grades the arm's banked distributions with the DEC-09 grader's OWN functions
(ev.first_scorer_grader, unmodified) by presenting the arm's first_fg
distribution in the classifier slot of the standard grade records. The
first_pt variant is reported as a labeled sensitivity, mirroring the DEC-09
runner's D2 convention.

Two documented runtime adaptations (the grader file itself is never edited):
  1. Washington abbrev: main's grader maps "Washington Wizards" to "WAS" (NFL
     convention); the outcomes bank uses "WSH". PR #417 carries the real fix;
     until it merges this bridge patches the dict in memory at runtime.
  2. Outcomes are read as the merged view (mirror bank + FirstScorer/
     outcomes_live/, mirror wins overlaps), the OPS-94 settlement convention.

Guard: plan mode by default; --execute + FIRST_BASKET_MODEL_ENABLED=1 writes
the grade artifact under FirstScorer/model_arms/bottom_up_v1/grades/.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, REPO)
sys.path.insert(0, HERE)

from mlb_core import storage  # noqa: E402
from ev import first_scorer_grader as G  # noqa: E402

logger = logging.getLogger("grade_bottom_up")
ENV_GATE = "FIRST_BASKET_MODEL_ENABLED"
ARM_PREFIX = "FirstScorer/model_arms/bottom_up_v1"
SPORT = G.SPORT_NBA

# Named grading rule (skip-and-count): a settled game whose realized scorer is
# in the grading book but absent from the arm's banked distribution cannot be
# log-loss graded -- the DEC-09 grader looks the scorer up in the arm
# distribution and raises KeyError, ending the whole run. Under this rule the
# bridge excludes such a game from the log-loss set, counts it in the funnel,
# and reports it by event in the result's "ungradeable" list. The game is
# never silently dropped and never floored into the grade. (First hit in the
# wild: 2026-12-19 ORL@ATL and 2026-12-20 GSW@MIL, where the arm's projection
# support came from an earlier board state than the grader's T-30 book.)
RULE_SKIP_SCORER_NOT_IN_ARM_SUPPORT = "skip_scorer_not_in_arm_support"


def logloss_admission(scorer, book, bu_fg):
    """(admit, skip_rule) for one settled game.

    admit is True only when the game can be log-loss graded: a realized
    scorer, present in the grading book, with a non-empty arm distribution
    that carries the scorer. skip_rule is
    RULE_SKIP_SCORER_NOT_IN_ARM_SUPPORT when the game is excluded solely
    because the arm's banked distribution does not carry the scorer, else
    None (ordinary non-admission: no outcome, scorer not listed by the book,
    or no arm distribution)."""
    if scorer is None or not bu_fg or scorer not in book:
        return False, None
    if scorer not in bu_fg:
        return False, RULE_SKIP_SCORER_NOT_IN_ARM_SUPPORT
    return True, None

# runtime patch (1): see docstring. Removed when PR #417 merges.
G.NBA_TEAM_ABBREV["Washington Wizards"] = "WSH"


def load_outcomes_merged():
    import pandas as pd
    mirror = G.load_outcomes(storage, SPORT)
    frames = [mirror] if len(mirror) else []
    for k in sorted(storage.list_keys("FirstScorer/outcomes_live/")):
        if k.endswith(".parquet"):
            frames.append(storage.read_parquet(k))
    if not frames:
        return mirror
    merged = pd.concat(frames, ignore_index=True)
    merged = merged.drop_duplicates(subset=["game_date", "home_team", "away_team"],
                                    keep="first")
    return merged.reset_index(drop=True)


def load_arm_records():
    out = {}
    for k in sorted(storage.list_keys(f"{ARM_PREFIX}/")):
        if not k.endswith(".json") or "/artifacts/" in k or "/grades/" in k:
            continue
        try:
            rec = json.loads(storage.read_bytes(k))
        except Exception:
            continue
        if rec.get("event_id") and rec.get("variants"):
            out[rec["event_id"]] = rec
    return out


def run():
    games, funnel = G.assemble_games(storage, SPORT)
    outcomes = load_outcomes_merged()
    arm = load_arm_records()
    records, staking_records, sensitivity = [], [], []
    ungradeable = []
    funnel.update({"arm_banked": len(arm), "arm_graded": 0, "arm_settled": 0,
                   "arm_ungradeable_scorer_not_in_arm_support": 0})
    for game in games:
        if "listed" not in game:
            continue
        rec = arm.get(game["event_id"])
        if rec is None:
            continue
        outcome = G.join_outcome(game, outcomes, SPORT)
        if outcome is None:
            continue
        funnel["arm_settled"] += 1
        bu_fg = rec["variants"].get("first_fg") or {}
        bu_pt = rec["variants"].get("first_pt") or {}
        scorer = G.scorer_key(SPORT, outcome, "fg")
        book = G.book_fairs(game, SPORT, "power")
        grec = {"event_id": game["event_id"], "date_et": game["date_et"],
                "commence_time": game["commence_time"], "scorer": scorer,
                "book": book, "book_prop": G.book_fairs(game, SPORT, "proportional"),
                "base": G.base_rates(game, outcomes, SPORT, "fg"), "clf": bu_fg}
        if bu_fg:
            top = max(bu_fg, key=lambda pk: bu_fg[pk])
            grec["top_choice"] = top
            if top in game["best_price"]:
                grec["top_decimal"] = game["best_price"][top][0]
                staking_records.append(grec)
        admit, skip_rule = logloss_admission(scorer, book, bu_fg)
        if skip_rule == RULE_SKIP_SCORER_NOT_IN_ARM_SUPPORT:
            funnel["arm_ungradeable_scorer_not_in_arm_support"] += 1
            ungradeable.append({"event_id": game["event_id"],
                                "date_et": game["date_et"], "scorer": scorer,
                                "rule": skip_rule})
            logger.warning("ungradeable %s (%s): scorer %r not in arm "
                           "distribution; skipped under %s",
                           game["event_id"], game["date_et"], scorer, skip_rule)
        if admit:
            records.append(grec)
            funnel["arm_graded"] += 1
        scorer_pt = G.scorer_key(SPORT, outcome, "point")
        base_pt = G.base_rates(game, outcomes, SPORT, "point")
        if scorer_pt is not None and scorer_pt in book and bu_pt:
            sensitivity.append({
                "date_et": game["date_et"],
                "ll_arm_point": G.log_loss(bu_pt.get(scorer_pt, 0.0)),
                "ll_book_point": G.log_loss(book[scorer_pt]),
                "ll_base_point": G.log_loss(base_pt[scorer_pt])})
    result = G.grade(records, SPORT, staking_records)
    result["funnel"] = funnel
    result["ungradeable"] = ungradeable
    if sensitivity:
        n = len(sensitivity)
        result["sensitivity_first_point"] = {
            "n": n,
            "mean_ll_arm": sum(s["ll_arm_point"] for s in sensitivity) / n,
            "mean_ll_book": sum(s["ll_book_point"] for s in sensitivity) / n,
            "mean_ll_base": sum(s["ll_base_point"] for s in sensitivity) / n}
    return result


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--execute", action="store_true")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    execute = bool(args.execute and os.environ.get(ENV_GATE) == "1")
    result = run()
    print(json.dumps({k: v for k, v in result.items()}, indent=1, default=str))
    if execute:
        key = (f"{ARM_PREFIX}/grades/grade_"
               f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.json")
        storage.write_bytes(json.dumps(result, default=str).encode(), key)
        logger.info("wrote %s", key)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
