"""OPS-20 (D) tests: per-row audit decomposition emitted by the serving path itself.

The contract under test (ev.serve_audit + ev.daily_projections.make_row / blend_p_over):
  1. Parity: for a served row, the audit record's final value is the served value.
  2. Post-transform: a transform that changes the served value (here a registered pre-blend
     isotonic calibrator) is reflected in the record, with its delta -- an audit emitted
     BEFORE the transform, or reconstructed from config, would fail these assertions.
  3. Decomposition: the recorded components (calibrated model prob, market prob, the a/b/c
     weights actually applied, the clamp) reproduce the final value; mu == mu_raw * mult.
"""
import pytest

from ev import daily_projections as dp
from ev import serve_audit as sa
from ev.props import build_consensus
from mlb_core.data import cockpit_form as cf
from mlb_core.risk.calibration import clear_pre_blend_calibrators, register_pre_blend_calibrator
from nhl.props import hierarchical as H
from tests.test_daily_projections_saves_parity import _offline, _saves_quotes  # noqa: F401  (fixture + quotes helper)
from tests.test_nhl_props_hierarchical import AS_OF, START
from tests.test_nhl_trained_board import PIDS, logs_with_ids


@pytest.fixture(autouse=True)
def _audit_sink():
    sa.drain()
    clear_pre_blend_calibrators()
    yield
    sa.drain()
    clear_pre_blend_calibrators()


def _trained_saves_row(mu=24.4, alpha=0.04, line=25.5):
    """One served trained-NHL-saves row through make_row, with a market consensus."""
    logs = logs_with_ids({(PIDS["Gus Goalie"], AS_OF, "saves"): (mu, alpha, "v1")})
    quotes = _saves_quotes("Gus Goalie", line)
    cons = build_consensus(quotes)[(cf.norm_name("Gus Goalie"), "saves", line)]
    table, sdef = logs.table_and_def("saves")
    row = dp.make_row("nhl", "saves", "Gus Goalie", cf.norm_name("Gus Goalie"),
                      table[cf.norm_name("Gus Goalie")], sdef, logs, line, cons, quotes,
                      "TOR", "BOS", f"nhl:{AS_OF}:TOR@BOS", START, 60.0)
    assert row is not None
    return row, cons, H.NegBinDist(mu, alpha).p_over(line)


def test_audit_record_matches_served_row_exactly():
    row, cons, raw_p = _trained_saves_row()
    records = sa.drain()
    assert len(records) == 1
    rec = records[0]
    # identity + provenance fields
    assert rec["prediction_id"].startswith("pred_")
    assert rec["sport"] == "nhl" and rec["stat"] == "saves"
    assert rec["player"] == "Gus Goalie" and rec["team"] == "TOR" and rec["opp"] == "BOS"
    assert rec["game_key"] == f"nhl:{AS_OF}:TOR@BOS" and rec["line"] == 25.5
    assert rec["engine"] == "nhl_trained_v1" and rec["nhl_model"] == "trained_v1"
    assert rec["trained_version"] == "v1"
    assert rec["postproc_version"] == sa.POSTPROC_VERSION
    assert len(rec["feature_schema_hash"]) == 64
    assert rec["code_git_sha"] and len(rec["code_git_sha"]) >= 7
    # the model probability the row serves is the raw trained probability, full precision
    assert rec["p_model_served"] == pytest.approx(raw_p, abs=1e-12)
    # parity: the audit final is the served blend, exactly as stamped on the row
    assert rec["p_final_field"] == "p_over_blend"
    assert rec["p_final_stamped"] == row["p_over_blend"]
    assert rec["p_final"] == pytest.approx(dp.blend_p_over(raw_p, cons.p_over, sport="nhl", stat="saves", trained=True), abs=1e-12)
    # the blend decomposition carries the weights actually applied (trained saves c = 0.35)
    assert rec["blend"]["c"] == pytest.approx(0.35)
    assert rec["blend"]["a"] == 0.0 and rec["blend"]["b"] == 1.0
    assert rec["blend"]["p_market"] == pytest.approx(cons.p_over)
    assert rec["blend"]["was_calibrated"] is False
    # the saves hardening transform is recorded as a non-served post stamp with its delta
    hard = [a for a in rec["adjustments"] if a["name"] == "saves_hardening"]
    assert len(hard) == 1 and hard[0]["served"] is False
    assert hard[0]["after"] == pytest.approx(row["saves_p_hardened"], abs=5e-5)


def test_audit_reflects_post_blend_input_transform():
    """Register a pre-blend calibrator that shifts the model probability by +0.05: the served
    blend changes, and the audit record must show the calibrated input and the changed final.
    An audit emitted before the transform would record the raw input and a stale final."""
    class _Shift:
        def predict(self, probs):
            return [min(0.99, p + 0.05) for p in probs]

    register_pre_blend_calibrator("nhl", "saves", _Shift())
    row, cons, raw_p = _trained_saves_row()
    records = sa.drain()
    assert len(records) == 1
    rec = records[0]
    blend = rec["blend"]
    assert blend["was_calibrated"] is True
    assert blend["p_model_input"] == pytest.approx(raw_p, abs=1e-12)
    assert blend["p_model_calibrated"] == pytest.approx(min(0.99, raw_p + 0.05), abs=1e-12)
    cal = [a for a in rec["adjustments"] if a["name"] == "pre_blend_calibration"]
    assert len(cal) == 1 and cal[0]["applied"] is True
    assert cal[0]["delta"] == pytest.approx(blend["p_model_calibrated"] - raw_p, abs=1e-12)
    # the served value moved with the transform, and the audit final is that moved value
    clear_pre_blend_calibrators()
    uncalibrated = dp.blend_p_over(raw_p, cons.p_over, sport="nhl", stat="saves", trained=True)
    assert rec["p_final"] != pytest.approx(uncalibrated, abs=1e-9)
    assert rec["p_final_stamped"] == row["p_over_blend"]


def test_audit_decomposition_reconstructs_final():
    row, cons, raw_p = _trained_saves_row()
    (rec,) = sa.drain()
    # blend components reproduce the final value in the blend's own (logit) algebra
    assert sa.reconstruct_blend(rec) == pytest.approx(rec["p_final"], abs=1e-12)
    # mu decomposition: final mu is the raw projection times the multiplier in force
    assert rec["mu"] == pytest.approx(rec["mu_raw"] * rec["calib_mult"], abs=1e-9)
    env = [a for a in rec["adjustments"] if a["name"] == "env_calib_mult"]
    assert len(env) == 1 and env[0]["before"] == rec["mu_raw"] and env[0]["after"] == rec["mu"]


def test_audit_emitted_for_hierarchical_nhl_row():
    """The shared (non-trained) NHL path emits too: same serving function, same blend path."""
    logs = logs_with_ids({})
    quotes = _saves_quotes("Gus Goalie", 25.5)
    cons = build_consensus(quotes)[(cf.norm_name("Gus Goalie"), "saves", 25.5)]
    table, sdef = logs.table_and_def("saves")
    row = dp.make_row("nhl", "saves", "Gus Goalie", cf.norm_name("Gus Goalie"),
                      table[cf.norm_name("Gus Goalie")], sdef, logs, 25.5, cons, quotes,
                      "TOR", "BOS", f"nhl:{AS_OF}:TOR@BOS", START, 60.0)
    if row is None:
        pytest.skip("fixture history too thin for a hierarchical saves row")
    (rec,) = sa.drain()
    assert rec["engine"] == "hierarchical_v1"
    assert rec["p_final_stamped"] == row["p_over_blend"]
    assert rec["blend"]["c"] == pytest.approx(0.15)  # BLEND_C_BY_SPORT_STAT nhl saves (board path)
    assert sa.reconstruct_blend(rec) == pytest.approx(rec["p_final"], abs=1e-12)


def test_blend_audit_kwarg_is_opt_in():
    """Callers that do not pass an audit dict get exactly the old behavior."""
    assert dp.blend_p_over(0.7, 0.5, c=0.0) == pytest.approx(0.5)
    assert dp.blend_p_over(None, 0.5, audit={}) is None
