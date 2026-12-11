"""Point-in-time discipline and stage-math fidelity for the pregame
generator. The fidelity tests are the PIT proof: the roll-forward
reproduces the trunk's OWN shipped pre-game rows for a banked game
(T1 game priors and T2 minute components) using only data from
before that game's date. Any target-date leakage would break the
equality.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

HERE = Path(__file__).resolve().parent
CANARY = HERE.parent
B = Path("/home/hatch/workspace/beezy")
sys.path.insert(0, str(CANARY))
sys.path.insert(0, str(B / "rebounds-shadow-arms"))

import pregame_generator as G  # noqa: E402
import reb_row_builder as RB  # noqa: E402

TARGET = "2026-12-01"


@pytest.fixture(scope="module")
def arch():
    return RB.load_archive()


@pytest.fixture(scope="module")
def gen(arch):
    return G.PregameGenerator(arch=arch)


def test_feature_asof_is_strictly_before_target(arch):
    fs = G.ForwardState(arch, TARGET)
    tg = arch["tg"].copy()
    tg["game_date"] = pd.to_datetime(tg["game_date"])
    expected = str(tg.loc[tg["game_date"] < TARGET, "game_date"]
                   .max().date())
    assert fs.feature_asof == expected
    assert fs.feature_asof < TARGET


def test_priors_state_equals_pregame_snapshot(arch):
    """For a player who played on the target date, the forward state
    is exactly the priors-v2 snapshot the trunk attached to that
    game (which is, by construction, his state after all earlier
    games)."""
    fs = G.ForwardState(arch, TARGET)
    pri = arch["pri"].copy()
    pri["game_date"] = pd.to_datetime(pri["game_date"])
    day = pri[pri["game_date"] == TARGET]
    assert len(day) > 50
    checked = 0
    for r in day.itertuples(index=False):
        st = fs.state.get(int(r.person_id))
        assert st is not None
        for col in ("min_mu", "reb36_mu", "pf36_mu", "min_var"):
            assert abs(st[col] - float(getattr(r, col))) < 1e-9, \
                (r.person_id, col)
        checked += 1
    assert checked > 50


def test_t1_rollforward_matches_shipped_priors(arch, gen):
    tg = arch["tg"]
    t1 = G.walk_t1(tg, pd.Timestamp(TARGET), gen.halflife)
    shipped = arch["t1"].copy()
    shipped["game_date"] = pd.to_datetime(shipped["game_date"])
    day = shipped[(shipped["game_date"] == TARGET) & (shipped["is_home"])]
    assert len(day) >= 5
    worst = 0.0
    for r in day.itertuples(index=False):
        pred = t1.apply_second_stage(
            t1.predict_game(int(r.team_id), int(r.opp_team_id)))
        for col in ("pace_g", "w_competitive", "w_blowout", "w_ot",
                    "ot_regime_total"):
            got = float(pred[col])
            want = float(getattr(r, col))
            worst = max(worst, abs(got - want) / max(abs(want), 1e-9))
    assert worst < 1e-6, worst


def test_t2_synthesis_matches_shipped_components(arch, gen):
    t2 = arch["t2"].copy()
    t2["game_date"] = pd.to_datetime(t2["game_date"])
    day = t2[t2["game_date"] == TARGET]
    gid = int(day["game_id"].iloc[0])
    rows_g = day[day["game_id"] == gid]
    team_id = int(rows_g["team_id"].iloc[0])
    rows_t = rows_g[rows_g["team_id"] == team_id]
    t1row = arch["t1"]
    t1row = t1row[pd.to_datetime(t1row["game_date"]) == TARGET]
    t1row = t1row[t1row["game_id"] == gid].iloc[0]
    t1w = {"w_competitive": float(t1row["w_competitive"]),
           "w_blowout": float(t1row["w_blowout"]),
           "w_ot": float(t1row["w_ot"]),
           "ot_regime_total": float(t1row["ot_regime_total"])}
    snap = arch["pri"]
    snap = snap[pd.to_datetime(snap["game_date"]) == TARGET]
    snap = snap[snap["game_id"] == gid].set_index("person_id")
    roster = [{"person_id": int(r.person_id),
               "min_mu": float(snap.loc[int(r.person_id), "min_mu"]),
               "pf36_mu": float(snap.loc[int(r.person_id), "pf36_mu"]),
               "role_starter": bool(r.role_starter), "core": True}
              for r in rows_t.itertuples(index=False)]
    out = G.synthesize_t2(roster, gen.fitres, t1w, gen.pooled_sd)
    by_pid = {r["person_id"]: r for r in out}
    cols = ["mu_comp", "sd_comp", "mu_blow", "sd_blow", "mu_ot",
            "sd_ot", "p_foul", "mu_foul", "sd_foul"]
    worst = 0.0
    for r in rows_t.itertuples(index=False):
        got = by_pid[int(r.person_id)]
        for col in cols:
            want = float(getattr(r, col))
            worst = max(worst, abs(got[col] - want))
    assert worst < 1e-6, worst
