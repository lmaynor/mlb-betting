"""
tests/test_first_basket_grader_skip.py -- DEC-09 bridge skip-and-count rule.

Regression coverage for the 2026-12-27 regrade crash: two banked bottom_up_v1
games (2026-12-19 ORL@ATL, actual first scorer Kingston Flemings; 2026-12-20
GSW@MIL, actual first scorer Brayden Burries) had their realized scorer in
the grader's T-30 book but absent from the arm's banked distribution, because
the arm's projection support came from an earlier board state than the book
the grader reads. The bridge admitted both games on `scorer in book` alone
and ev.first_scorer_grader.grade() raised KeyError on the arm lookup, ending
the run with 0 of 36 games graded.

The fix lives in the bridge (beezy-ops/first-basket-v1/grade_bottom_up.py):
logloss_admission() excludes such a game from the log-loss set under the
named rule RULE_SKIP_SCORER_NOT_IN_ARM_SUPPORT (skip-and-count), so the
remaining games grade. The grader itself is unmodified.

On unpatched code the admission tests fail (no logloss_admission /
RULE_SKIP_SCORER_NOT_IN_ARM_SUPPORT in the bridge) and the crash test shows
the KeyError the unfiltered record set produces.
"""
import importlib.util
import os
from pathlib import Path

import pytest

os.environ.setdefault("GCS_BUCKET", "concrete-crow-445205-m4-mlb-data")
os.environ.setdefault("GOOGLE_CLOUD_PROJECT", "concrete-crow-445205-m4")

ROOT = Path(__file__).resolve().parents[1]

_gspec = importlib.util.spec_from_file_location(
    "first_scorer_grader", str(ROOT / "ev" / "first_scorer_grader.py"))
G = importlib.util.module_from_spec(_gspec)
_gspec.loader.exec_module(G)

_bspec = importlib.util.spec_from_file_location(
    "grade_bottom_up",
    str(ROOT / "beezy-ops" / "first-basket-v1" / "grade_bottom_up.py"))
B = importlib.util.module_from_spec(_bspec)
_bspec.loader.exec_module(B)


def _dist(names, p=0.1):
    d = {n: p for n in names}
    z = sum(d.values())
    return {k: v / z for k, v in d.items()}


def _grec(scorer, book_names, clf_names):
    """A grade record the way grade_bottom_up.run() builds one."""
    return {
        "event_id": "evt", "date_et": "2026-12-19", "commence_time": "",
        "scorer": scorer,
        "book": _dist(book_names),
        "book_prop": _dist(book_names),
        "base": _dist(book_names),
        "clf": _dist(clf_names),
        "top_choice": clf_names[0], "top_decimal": 5.0,
    }


# The two real failure shapes (names as banked; supports as banked).
FLEMINGS_BOOK = ["desmond bane", "dyson daniels", "goga bitadze",
                 "jalen suggs", "kingston flemings", "luguentz dort",
                 "nickeil alexander walker", "onyeka okongwu",
                 "tristan da silva", "wendell carter"]
FLEMINGS_ARM = ["desmond bane", "dyson daniels", "goga bitadze",
                "jalen suggs", "luguentz dort", "nickeil alexander walker",
                "onyeka okongwu", "tristan da silva"]
BURRIES_BOOK = ["brandin podziemski", "brayden burries", "charles bassey",
                "gui santos", "kel el ware", "kyle kuzma", "ousmane dieng",
                "ryan rollins", "stephen curry", "yaxel lendeborg"]
BURRIES_ARM = ["brandin podziemski", "charles bassey", "kel el ware",
               "kyle kuzma", "ousmane dieng", "ryan rollins",
               "stephen curry", "tyler herro", "yaxel lendeborg"]


class TestCrashReproduction:
    def test_unfiltered_record_crashes_the_grader(self):
        """The pre-fix failure, with the grader's own code: a record whose
        scorer is in the book but not the arm distribution raises KeyError
        inside grade(), which is why the 2026-12-27 regrade wrote nothing."""
        rec = _grec("kingston flemings", FLEMINGS_BOOK, FLEMINGS_ARM)
        with pytest.raises(KeyError, match="kingston flemings"):
            G.grade([rec], G.SPORT_NBA, [])

    def test_second_real_shape_crashes_too(self):
        rec = _grec("brayden burries", BURRIES_BOOK, BURRIES_ARM)
        with pytest.raises(KeyError, match="brayden burries"):
            G.grade([rec], G.SPORT_NBA, [])


class TestSkipAndCountAdmission:
    def test_scorer_missing_from_arm_support_is_skipped_under_named_rule(self):
        admit, rule = B.logloss_admission(
            "kingston flemings", _dist(FLEMINGS_BOOK), _dist(FLEMINGS_ARM))
        assert admit is False
        assert rule == B.RULE_SKIP_SCORER_NOT_IN_ARM_SUPPORT
        assert rule == "skip_scorer_not_in_arm_support"

    def test_burries_shape_is_skipped_under_named_rule(self):
        admit, rule = B.logloss_admission(
            "brayden burries", _dist(BURRIES_BOOK), _dist(BURRIES_ARM))
        assert admit is False
        assert rule == B.RULE_SKIP_SCORER_NOT_IN_ARM_SUPPORT

    def test_gradeable_game_is_still_admitted(self):
        admit, rule = B.logloss_admission(
            "jalen suggs", _dist(FLEMINGS_BOOK), _dist(FLEMINGS_ARM))
        assert admit is True
        assert rule is None

    def test_ordinary_non_admission_carries_no_skip_rule(self):
        # scorer not listed by the book: excluded as before, not counted
        # under the skip rule.
        admit, rule = B.logloss_admission(
            "franz wagner", _dist(FLEMINGS_BOOK), _dist(FLEMINGS_ARM))
        assert admit is False
        assert rule is None
        # no realized scorer / no arm distribution: same.
        assert B.logloss_admission(None, _dist(FLEMINGS_BOOK),
                                   _dist(FLEMINGS_ARM)) == (False, None)
        assert B.logloss_admission("jalen suggs", _dist(FLEMINGS_BOOK),
                                   {}) == (False, None)

    def test_filtered_record_set_grades_without_crashing(self):
        """The bridge's post-fix flow over both real shapes plus one
        gradeable game: the two problem games are excluded under the rule
        and grade() completes on the rest instead of dying on the first."""
        candidates = [
            _grec("kingston flemings", FLEMINGS_BOOK, FLEMINGS_ARM),
            _grec("brayden burries", BURRIES_BOOK, BURRIES_ARM),
            _grec("jalen suggs", FLEMINGS_BOOK, FLEMINGS_ARM),
        ]
        records, skipped = [], []
        for rec in candidates:
            admit, rule = B.logloss_admission(rec["scorer"], rec["book"],
                                              rec["clf"])
            if admit:
                records.append(rec)
            elif rule == B.RULE_SKIP_SCORER_NOT_IN_ARM_SUPPORT:
                skipped.append(rec["scorer"])
        assert skipped == ["kingston flemings", "brayden burries"]
        out = G.grade(records, G.SPORT_NBA, [])
        assert out["n_graded"] == 1
