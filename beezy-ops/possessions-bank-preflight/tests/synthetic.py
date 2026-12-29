"""Synthetic possessions fixtures reproducing the 4 known bank defects.

These are NOT real bank rows. They mimic the schema (DATA_DICTIONARY.md) so the
validator can be proven to flag exactly the defect shapes the Dec 28 MOD-39
ruling describes. Which real game ids carry the defects is not known from git.
"""
import pandas as pd

REG_LEN, OT_LEN = 720.0, 300.0
PER_PERIOD = 6          # possessions per regulation period
PER_OT = 4


def make_game(game_id, ot_periods=0):
    """One clean game: alternating 2-point possessions, tied at end of regulation."""
    rows, seq, sh, sa = [], 0, 0, 0
    periods = [(p, REG_LEN, PER_PERIOD) for p in range(1, 5)]
    periods += [(5 + i, OT_LEN, PER_OT) for i in range(ot_periods)]
    abs0 = 0.0
    for p, plen, n in periods:
        step = plen / n
        for k in range(n):
            clock = plen - k * step
            home_scores = (k % 2 == 0)
            rows.append(dict(
                game_id=game_id, poss_seq=seq, start_period=p, end_period=p,
                start_clock_seconds=clock, start_abs=abs0 + k * step,
                score_home_start=sh, score_away_start=sa,
                poss_points_exact=2.0))
            if home_scores:
                sh += 2
            else:
                sa += 2
            seq += 1
        abs0 += plen
    return pd.DataFrame(rows)


def first_ot_index(df):
    return df.index[df["start_period"] >= 5][0]


def defect_mislabeled_ot_opening(df):
    """OT-opening possession labeled start_period=4 (known defect type 1)."""
    d = df.copy()
    d.loc[first_ot_index(d), "start_period"] = 4
    return d


def defect_mislabeled_ot_opening_real_shape(df):
    """Shape seen in the real bank (games 22300752 and 22200356 in the staged copy):
    the OT-opening possession carries start_period=4 AND a regulation-style clock
    with a start_abs consistent with that wrong label, while end_period is 5. P3
    cannot see this; P6 (regulation tie) and P8 can."""
    d = df.copy()
    i = first_ot_index(d)
    d.loc[i, "start_period"] = 4
    d.loc[i, "start_clock_seconds"] = 234.0
    d.loc[i, "start_abs"] = 2646.0
    return d


def defect_dead_ball_ft_in_ot_start(df):
    """A dead-ball OT-opening free throw folded into the first period-5 start score
    (known defect type 2): the start score is +1 for the home team."""
    d = df.copy()
    i = first_ot_index(d)
    d.loc[i:, "score_home_start"] = d.loc[i:, "score_home_start"] + 1
    return d


def unrepaired_bank():
    """3 games with defect 1, 1 with defect 2, 1 real-shaped defect 1, 4 clean controls."""
    parts = []
    for gid in (101, 102, 103):
        parts.append(defect_mislabeled_ot_opening(make_game(gid, ot_periods=1)))
    parts.append(defect_dead_ball_ft_in_ot_start(make_game(104, ot_periods=1)))
    parts.append(defect_mislabeled_ot_opening_real_shape(make_game(105, ot_periods=1)))
    parts.append(make_game(201, ot_periods=0))
    parts.append(make_game(202, ot_periods=1))
    parts.append(make_game(203, ot_periods=2))
    parts.append(make_game(204, ot_periods=0))
    return pd.concat(parts, ignore_index=True)


def repaired_bank():
    """Same 9 games with the four defects corrected."""
    return pd.concat([make_game(g, ot_periods=1) for g in (101, 102, 103, 104, 105)]
                     + [make_game(201, 0), make_game(202, 1), make_game(203, 2),
                        make_game(204, 0)], ignore_index=True)
