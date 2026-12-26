"""
OPS-225 S1 wide-window participation arm configuration.

Frozen preregistration: ~/workspace/beezy/OPS-225-S1-PREREG-2026-12-25.md
Pure configuration and helper functions; shares no mutable state with the control arm.
"""

from __future__ import annotations

from datetime import datetime, timezone

import candidate as cand
from risk import RiskConfig

S1_CANDIDATE_ID = "ops225_s1_wide_window_v1"
S1_STATE_DIR = "~/workspace/beezy/mak02-participation-s1"
QUOTES_STOP_TS = datetime(2027, 1, 17, 23, 59, 0, tzinfo=timezone.utc).timestamp()

# Defaults only; used solely to predict the control arm's split assignment, never to decide for S1.
FROZEN_CFG = cand.CandidateConfig()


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
    """Return the preregistered RiskConfig for OPS-225 S1 ($5 per-game concurrent cap)."""
    return RiskConfig(
        max_loss_per_quote=1.00,
        max_concurrent_exposure=20.00,
        start_lock_concurrent=2.00,
        shared_component_cap=5.00,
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
