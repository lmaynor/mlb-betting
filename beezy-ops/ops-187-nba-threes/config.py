"""OPS-187 frozen config. Mirrors PREREG.md; changing any value after the
fit requires a new preregistration."""
from datetime import date

FIT_SEASONS = (2021, 2022, 2023, 2024)          # season field, 2021-22..2024-25
DEV_START, DEV_END = date(2025, 10, 21), date(2026, 1, 31)
HOLDOUT_START, HOLDOUT_END = date(2026, 2, 1), date(2026, 4, 13)

EWM_HALFLIFE_GAMES = 10          # volume/pace/concession features (OPS-184)
MAKE_RATE_HALFLIFE_GAMES = 40    # Q2: slow EWM form, 30-50 band
CAREER_PRIOR_ATTEMPTS = 250.0    # Q2: M_career, fit-window band 150-350
RECENT_PRIOR_ATTEMPTS = 375.0    # Q2: M_recent, fit-window band 250-500
OPP_PCT_PRIOR_ATTEMPTS = 400.0   # Q5: heavy shrink on opp 3P% allowed
MINUTES_NODES = 7                # Q4: OPS-184 grid
MAX_3PM = 20                     # PMF grid 0..20 + tail bucket at 21
RUNGS = tuple(x + 0.5 for x in range(0, 10))   # 0.5 .. 9.5, all priced

BARS = {
    "B1_gain_min": 0.0, "B1_lb95_min": -0.0003,
    "B2_slope": (0.88, 1.12),
    "B3_low_band_pp": 2.5, "B3_shift_removal_min": 0.5,
    "ECE_max": 0.022, "bias_pp_max": 1.25,
    "holdout_lined_n_min": 2500, "dev_lined_n_min": 4000, "slice_n_min": 300,
}
BLEND_BAND_CURRENT = 0.25        # Q8: 0.25 -> 0.26 decided on holdout only
MEMORY_GATE_MB = 1536

CACHE = "~/workspace/beezy/modeling-build1-cache"
BP_THREES = CACHE + "/bp_nba_props_threes.parquet"
JOINED_THREES = CACHE + "/joined_imp_nba_props_threes.parquet"
BOX_DIR = CACHE + "/NBA/hoopr/player_boxscores"

# Shard plan (Dec 10, 2026 shard directive amendment to PREREG.md; grade-time
# bands frozen here, situation dims are stored panel columns shard_*)
SHARD_MIN_N_CLAIM = 100
MODEL_PROB_BANDS = ((0.0, 0.35), (0.35, 0.45), (0.45, 0.55), (0.55, 0.65), (0.65, 1.01))
EDGE_BANDS = ((0.0, 0.03), (0.03, 0.07), (0.07, 0.12), (0.12, 9.9))
SHARD_DIMS = ("shard_price_band", "shard_line", "shard_home_away", "shard_position",
              "shard_usage_tier", "shard_opp_strength", "shard_rest_band",
              "shard_game_total_band")
