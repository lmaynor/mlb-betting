"""Preregistered constants and data paths for OPS-185 (NBA Rebounds + Assists)."""

import os

# Seasons & evaluation windows (inclusive YYYY-MM-DD bounds)
FIT_SEASONS = ["2022-23", "2023-24", "2024-25"]

FIT_WINDOW = ("2022-10-01", "2025-06-30")
DEV_WINDOW = ("2025-10-21", "2026-01-31")
HOLDOUT_WINDOW = ("2026-02-01", "2026-04-13")  # frozen, grade once

WINDOWS = {
    "fit": FIT_WINDOW,
    "dev": DEV_WINDOW,
    "holdout": HOLDOUT_WINDOW,
}

# Simulation & PMF grid
RA_GRID = tuple(range(61))  # integer grid 0..60
RA_TAIL_BUCKET = "61+"
N_DRAWS = 4000

# Grading & promotion bars
ECE_MAX = 0.022
BIAS_PP_MAX = 1.25
SLOPE_LO = 0.85
SLOPE_HI = 1.15
MIN_LINED_N = 2500

W_STAR_FAIL_MAX = 0.05       # < 0.05: fail / rework
W_STAR_REFINEMENT_MAX = 0.10 # 0.05 - 0.10: refinement
W_STAR_SHADOW_MIN = 0.10     # >= 0.10: shadow blend role (with blended-beats-market LB95 > 0)
W_STAR_LEAKAGE_FLAG = 0.40   # > 0.40: leakage audit flag

# Data paths (~-expanded)
MOD36_FRAMES_DIR = os.path.expanduser("~/workspace/beezy/mod-pra-refinement/data")
FRAME_DEV_V7_PATH = os.path.join(MOD36_FRAMES_DIR, "frame_new_dev_v7.parquet")
FRAME_2425_PATH = os.path.join(MOD36_FRAMES_DIR, "frame_new_2425.parquet")
FRAME_2526_PATH = os.path.join(MOD36_FRAMES_DIR, "frame_new_2526.parquet")

OUTCOMES_PATH = os.path.expanduser(
    "~/workspace/beezy/refit-program/duck02/player_game_repaired.parquet"
)
PERSON_MAP_PATH = os.path.expanduser("~/workspace/beezy/mod03e/data/person_map.parquet")
TEAM_MAP_PATH = os.path.expanduser("~/workspace/beezy/mod03e/data/team_map.parquet")
TEAM_GAME_PATH = os.path.expanduser("~/workspace/beezy/engine-build/tables/team_game.parquet")
PRIORS_V2_PATH = os.path.expanduser(
    "~/workspace/beezy/engine-build/tables/priors_v2_snapshots.parquet"
)
T2_MIXTURE_PATH = os.path.expanduser(
    "~/workspace/beezy/engine-build/tables/t2_minutes_mixture.parquet"
)
T1_GAME_PRIORS_PATH = os.path.expanduser(
    "~/workspace/beezy/engine-build/tables/t1_game_priors.parquet"
)
T2_2526_PATH = os.path.join(MOD36_FRAMES_DIR, "t2_new_2526.parquet")

# GCS / gcloud settings for BettingPros RA download
GCLOUD_BIN = os.path.expanduser("~/google-cloud-sdk/bin/gcloud")
GOOGLE_APPLICATION_CREDENTIALS = os.path.expanduser(
    "~/.config/gcloud/legacy_credentials/lmaynor21@gmail.com/adc.json"
)

# Market witness constants (grading witness only, never model inputs)
BP_RA_GCS_PREFIX = "gs://concrete-crow-445205-m4-mlb-data/Odds/bettingpros_nba/rebounds-assists/"
BP_RA_MARKET_ID = 337
BESTBOOK_MARKET_CODE = "player_rebounds_assists"
