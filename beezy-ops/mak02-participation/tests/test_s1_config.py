"""Tests for OPS-225 S1 configuration, reserve table, and control window."""

from __future__ import annotations

import dataclasses
import importlib
import json
import os
from datetime import datetime, timezone

import pytest

import candidate as cand
import s1_config
from risk import RiskConfig
from s1_config import (
    FROZEN_CFG,
    QUOTES_STOP_TS,
    S1_CANDIDATE_ID,
    S1_STATE_DIR,
    control_window,
    reserve_cents,
    s1_candidate_config,
    s1_risk_config,
)


def test_s1_constants_and_frozen_cfg():
    assert S1_CANDIDATE_ID == "ops225_s1_wide_window_v1"
    assert S1_STATE_DIR == "~/workspace/beezy/mak02-participation-s1"
    assert QUOTES_STOP_TS == datetime(2027, 1, 17, 23, 59, 0, tzinfo=timezone.utc).timestamp()

    manifest_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "manifest.json"
    )
    payload_cfg = json.loads(open(manifest_path, encoding="utf-8").read())["payload"]["candidate_config"]
    assert FROZEN_CFG.split_salt == payload_cfg["split_salt"]
    assert FROZEN_CFG.live_arm_fraction == payload_cfg["live_arm_fraction"]

    valid = {f.name for f in dataclasses.fields(cand.CandidateConfig)}
    manifest_cfg = cand.CandidateConfig(
        **{k: (tuple(v) if isinstance(v, list) else v) for k, v in payload_cfg.items() if k in valid}
    )
    assert FROZEN_CFG == manifest_cfg
    rfq_ids = [f"rfq-split-{i}" for i in range(25)]
    assert [cand.split_arm(r, FROZEN_CFG) for r in rfq_ids] == [
        cand.split_arm(r, manifest_cfg) for r in rfq_ids
    ]


def test_s1_candidate_config_exact_fields():
    cfg = s1_candidate_config()
    assert cfg.candidate_id == S1_CANDIDATE_ID
    assert cfg.sport == "nba"
    assert cfg.min_legs == 2
    assert cfg.max_legs is None
    assert cfg.tick == 0.01
    assert cfg.primary_band == (0.603, 0.90)
    assert cfg.secondary_band == (0.90, 0.97)
    assert cfg.timing_min_minutes == 10.0
    assert cfg.timing_max_minutes == 840.0
    assert cfg.max_start_span_hours == 14.0
    assert cfg.quote_lifetime_sec == 10.0
    assert cfg.max_leg_input_age_sec == 600.0
    assert cfg.snapshot_to_transmission_max_ms == 250.0
    assert cfg.ack_pause_after_ms == 500.0
    assert cfg.cancel_fair_fall == 0.005
    assert cfg.venue_one_contract_response_documented is False
    assert cfg.allowed_resolved_quantities == (1.0,)
    assert cfg.fee_rate == 0.07
    assert cfg.max_fee_per_contract == 0.02
    assert cfg.min_winning_payoff_margin == 0.02
    assert cfg.live_arm_fraction == 1.0
    assert cfg.split_salt == "ops225_s1_wide_window_v1:split:v1"
    assert cfg.max_primary_responses == 6000
    assert cfg.max_secondary_responses == 1500
    assert cfg.max_secondary_executions == 100
    assert cfg.max_primary_exec_per_component == 10
    assert cfg.max_primary_exec_per_date == 20
    assert cfg.participation_failure_responses == 200
    assert cfg.secondary_max_response_share == 0.20
    assert cfg.secondary_max_concurrent_exposure == 4.0


def test_s1_risk_config_exact_fields():
    rc = s1_risk_config()
    assert isinstance(rc, RiskConfig)
    assert rc.max_loss_per_quote == 1.00
    assert rc.max_concurrent_exposure == 20.00
    assert rc.start_lock_concurrent == 2.00
    assert rc.shared_component_cap == 10.00
    assert rc.campaign_envelope == 60.00
    assert rc.secondary_sub_envelope == 10.00
    assert rc.secondary_max_concurrent == 4.00


@pytest.mark.parametrize(
    "fair_no,minutes_out,expected",
    [
        (0.75, 120.0, 0.0),
        (0.75, 60.0, 0.0),
        (0.603, 120.1, 0.010),
        (0.75, 120.1, 0.010),
        (0.85, 120.1, 0.010),
        (0.8501, 120.1, 0.005),
        (0.92, 120.1, 0.005),
        (0.9201, 120.1, 0.0),
        (0.60, 300.0, 0.0),
        (0.6029, 300.0, 0.0),
    ],
)
def test_reserve_cents_boundaries(fair_no, minutes_out, expected):
    assert reserve_cents(fair_no, minutes_out) == pytest.approx(expected)


@pytest.mark.parametrize(
    "minutes_out,expected",
    [
        (9.49, False),
        (9.5, True),
        (30.0, True),
        (60.5, True),
        (60.51, False),
        (120.0, False),
    ],
)
def test_control_window_boundaries(minutes_out, expected):
    assert control_window(minutes_out) is expected


def test_r3_f6_frozen_cfg_fails_hard_on_missing_or_invalid_manifest(tmp_path, monkeypatch):
    # Nonexistent manifest file -> RuntimeError on reload
    missing_path = tmp_path / "does_not_exist.json"
    monkeypatch.setattr(s1_config, "MANIFEST_PATH", str(missing_path))
    with pytest.raises(RuntimeError):
        importlib.reload(s1_config)

    # Malformed JSON -> RuntimeError on reload
    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{not valid json", encoding="utf-8")
    monkeypatch.setattr(s1_config, "MANIFEST_PATH", str(bad_json))
    with pytest.raises(RuntimeError):
        importlib.reload(s1_config)

    # Missing split_salt / payload.candidate_config -> RuntimeError
    incomplete = tmp_path / "incomplete.json"
    incomplete.write_text(json.dumps({"payload": {"candidate_config": {"live_arm_fraction": 0.8}}}), encoding="utf-8")
    monkeypatch.setattr(s1_config, "MANIFEST_PATH", str(incomplete))
    with pytest.raises(RuntimeError):
        importlib.reload(s1_config)
