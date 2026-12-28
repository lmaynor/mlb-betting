"""Component feature builders for OPS-185 (shared-draw joint construction).

Rebound and assist lambdas are parameterized by separate component feature sets
(never a collapsed single RA rate, per the agy ruling).

Note: rebound chances / potential assists tracking series are NOT banked; v1 uses
banked proxies; tracking features are a v2 refinement.
"""

from typing import Mapping, Sequence, Union

import pandas as pd

RowOrFrame = Union[pd.DataFrame, pd.Series, Mapping[str, object]]

EXCLUDED_FEATURES = {
    "realized_minutes": "Post-game realized playing time; leaks outcome.",
    "realized_possessions": "Post-game realized possessions on floor; leaks outcome.",
    "realized_box_totals": "Post-game box score counts (reb, ast, pts, etc.); leaks outcome.",
    "market_odds_lines": "Market odds/lines are grading witness only, never a model input.",
    "bp_team_column": "BettingPros team column reflects current team, not historical game team.",
    "collapsed_ra_rate": "Single collapsed RA rate violates separate component lambda structure.",
}

_REB_REQUIRED = ("reb36_mu", "exp_minutes")
_REB_OPTIONAL = (
    "t1_pace",
    "oreb36_mu",
    "dreb36_mu",
    "oreb_rate",
    "dreb_rate",
    "started",
    "is_starter",
    "starter_prob",
)

_AST_REQUIRED = ("ast36_mu", "exp_minutes")
_AST_OPTIONAL = ("t1_pace", "t1_pts")


def _extract_features(
    data: RowOrFrame,
    required: Sequence[str],
    optional: Sequence[str],
) -> Union[pd.DataFrame, dict]:
    """Extract required and available optional columns from a DataFrame or row mapping."""
    if isinstance(data, pd.DataFrame):
        missing = [col for col in required if col not in data.columns]
        if missing:
            raise KeyError(f"Missing required feature columns: {missing}")
        cols = list(required) + [col for col in optional if col in data.columns]
        return data[cols].copy()

    missing = [col for col in required if col not in data]
    if missing:
        raise KeyError(f"Missing required feature keys: {missing}")
    out = {col: data[col] for col in required}
    for col in optional:
        if col in data:
            out[col] = data.get(col)
    return out


def rebound_features(data: RowOrFrame) -> Union[pd.DataFrame, dict]:
    """Build rebound component features from banked pregame frame columns.

    Rebound chances tracking series are NOT banked; v1 uses banked proxies
    (reb36_mu, optional oreb/dreb split rates, exp_minutes, t1_pace, started proxy);
    tracking features are a v2 refinement.
    """
    return _extract_features(data, _REB_REQUIRED, _REB_OPTIONAL)


def assist_features(data: RowOrFrame) -> Union[pd.DataFrame, dict]:
    """Build assist component features from banked pregame frame columns.

    Potential assists tracking series are NOT banked; v1 uses banked proxies
    (ast36_mu, exp_minutes, t1_pace, t1_pts); tracking features are a v2 refinement.
    """
    return _extract_features(data, _AST_REQUIRED, _AST_OPTIONAL)
