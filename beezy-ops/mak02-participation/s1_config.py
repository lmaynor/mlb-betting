"""
OPS-225 S1 wide-window participation arm configuration.

Frozen preregistration: ~/workspace/beezy/OPS-225-S1-PREREG-2026-12-25.md
Pure configuration and helper functions; shares no mutable state with the control arm.
"""

from __future__ import annotations

import dataclasses
import json
import os
from datetime import datetime, timezone

import candidate as cand
from risk import RiskConfig

S1_CANDIDATE_ID = "ops225_s1_wide_window_v1"
S1_STATE_DIR = "~/workspace/beezy/mak02-participation-s1"
S1_CONFIRM_SAFETY_MARGIN_S = 0.5
# DECIDED (F11): exclusive upper bound -- no entry and no transmission at or after this instant.
QUOTES_STOP_TS = datetime(2027, 1, 17, 23, 59, 0, tzinfo=timezone.utc).timestamp()


if "MANIFEST_PATH" not in globals():
    MANIFEST_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "manifest.json")


def _load_frozen_cfg(manifest_path: str | None = None) -> cand.CandidateConfig:
    """Load the control arm's pinned CandidateConfig from manifest.json.

    Fails hard with RuntimeError on missing/unreadable manifest, invalid JSON,
    missing payload.candidate_config, or missing split_salt / live_arm_fraction.
    """
    path = MANIFEST_PATH if manifest_path is None else manifest_path
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        if not isinstance(data, dict):
            raise ValueError("manifest JSON root must be an object")
        payload = data["payload"]
        if not isinstance(payload, dict):
            raise ValueError("manifest payload must be an object")
        raw_cfg = payload["candidate_config"]
        if not isinstance(raw_cfg, dict):
            raise ValueError("manifest payload.candidate_config must be an object")
        for required_key in ("split_salt", "live_arm_fraction"):
            if required_key not in raw_cfg or raw_cfg[required_key] is None:
                raise KeyError(f"candidate_config missing required field {required_key!r}")
        valid_fields = {f.name for f in dataclasses.fields(cand.CandidateConfig)}
        kwargs = {}
        for k, v in raw_cfg.items():
            if k not in valid_fields:
                continue
            kwargs[k] = tuple(v) if isinstance(v, list) else v
        return cand.CandidateConfig(**kwargs)
    except Exception as exc:
        raise RuntimeError(f"failed to load FROZEN_CFG from {path!r}: {exc}") from exc


# Pinned from manifest.json payload.candidate_config; used solely to predict the
# control arm's split assignment, never to decide for S1.
FROZEN_CFG = _load_frozen_cfg()


def s1_candidate_config() -> cand.CandidateConfig:
    """Return the preregistered CandidateConfig for OPS-225 S1."""
    return cand.CandidateConfig(
        candidate_id=S1_CANDIDATE_ID,
        sport="nba",
        min_legs=2,
        max_legs=None,
        tick=0.01,
        primary_band=(0.603, 0.90),
        secondary_band=(0.90, 0.97),
        timing_min_minutes=10.0,
        timing_max_minutes=840.0,
        max_start_span_hours=14.0,
        quote_lifetime_sec=10.0,
        max_leg_input_age_sec=600.0,
        snapshot_to_transmission_max_ms=250.0,
        ack_pause_after_ms=500.0,
        cancel_fair_fall=0.005,
        venue_one_contract_response_documented=False,
        allowed_resolved_quantities=(1.0,),
        fee_rate=0.07,
        max_fee_per_contract=0.02,
        min_winning_payoff_margin=0.02,
        live_arm_fraction=1.0,
        split_salt="ops225_s1_wide_window_v1:split:v1",
        max_primary_responses=6000,
        max_secondary_responses=1500,
        max_secondary_executions=100,
        max_primary_exec_per_component=10,
        max_primary_exec_per_date=20,
        participation_failure_responses=200,
        secondary_max_response_share=0.20,
        secondary_max_concurrent_exposure=4.0,
    )


def s1_risk_config() -> RiskConfig:
    """Return the preregistered RiskConfig for OPS-225 S1.

    `shared_component_cap` stays $10.00 (per game/player/component concurrent in the
    base gate). The $5.00 per-game concurrent and cumulative limits live in `S1RiskGate`.
    """
    return RiskConfig(
        max_loss_per_quote=1.00,
        max_concurrent_exposure=20.00,
        start_lock_concurrent=2.00,
        shared_component_cap=10.00,
        campaign_envelope=60.00,
        secondary_sub_envelope=10.00,
        secondary_max_concurrent=4.00,
    )


def reserve_cents(fair_no: float, minutes_out: float) -> float:
    """Early-window reserve in dollars (>120 min out only)."""
    if minutes_out <= 120.0:
        return 0.0
    if 0.603 <= fair_no <= 0.85:
        return 0.010
    if 0.85 < fair_no <= 0.92:
        return 0.005
    return 0.0


def control_window(minutes_out: float) -> bool:
    """Return True when `minutes_out` lies inside the frozen 10-60m window (+/-0.5m guard)."""
    return 9.5 <= minutes_out <= 60.5
