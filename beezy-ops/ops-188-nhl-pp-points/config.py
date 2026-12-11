"""OPS-188 NHL Power-Play Points thick model — frozen config (mirrors PREREG.md).

Changing anything here after Dec 10, 2026 requires a new preregistration.
"""
from datetime import date

# Windows (frozen, PREREG / ruling Q4)
EXCLUDED_SEASONS = (2020, 2021)  # season_year values with unpopulated PPP column
BURNIN_TEAM_GAMES = 20           # first 20 team games of 2021-22: EWM burn-in only
FIT_START, FIT_END = date(2021, 10, 19), date(2024, 6, 30)   # post-burn-in applied in code
DEV_START, DEV_END = date(2024, 10, 1), date(2026, 11, 29)
FORWARD_START = date(2026, 11, 30)  # BestBook tape priced holdout begins

# Data paths (data never enters git)
NHLROOT = "~/workspace/beezy/res07-work/data/nhlroot"
SKATER_MASTER = NHLROOT + "/NHL/skater_boxscores_master.csv"
TEAM_MASTER = NHLROOT + "/NHL/team_boxscores_master.csv"
GAMES_MASTER = NHLROOT + "/NHL/games_master.csv"
SHOTS_DIR = NHLROOT + "/NHL/shots"
TOI_STATE = "~/workspace/beezy/goals-vnext-v11-2026-12-07/toi_state.csv"
NHL_ADV_STRENGTH_TOI = "~/workspace/beezy/nhl-advanced/player_strength_toi.csv"
BESTBOOK_TAPE_DIR = "~/workspace/beezy/live-odds-measurement"
BESTBOOK_MARKET = "player_power_play_points"

# Panel rules (PREREG: relaxed multi-book rule, stated — ruling Q4)
SKIN_FAMILIES = {  # shared-feed skins collapse to one independent book
    "betmgm": "mgm", "borgata": "mgm",
    "draftkings": "dk",
    "fanduel": "fd",
    "caesars": "czr", "williamhill": "czr",
}
UNMATCHED_RATE_FLAG = 0.005

# Accrual gates (ruling Q4)
GATE1_SETTLED_N = 150    # lead / smoke read only
GATE2_SETTLED_N = 500    # model-level claim floor (target 1000)
SHARD_CLAIM_N = 100      # shard claim floor, clustered CI entirely > 0

# Bars (frozen, PREREG)
BAR_LINED_BIAS_PP = 0.015
BAR_POP_BIAS_PP = 0.005
BAR_SLOPE_LO, BAR_SLOPE_HI = 0.85, 1.15
BAR_SLOPE_TIGHT_LO, BAR_SLOPE_TIGHT_HI = 0.90, 1.10  # at N >= 1000
BAR_LINED_ECE = 0.020
BAR_POP_ECE = 0.010
RUNGS = (0.5, 1.5, 2.5)

# Shard bands (frozen)
MODEL_PROB_BANDS = [(0.0, 0.15), (0.15, 0.25), (0.25, 0.35), (0.35, 0.45), (0.45, 1.01)]
EDGE_BANDS = [(-1.0, 0.0), (0.0, 0.02), (0.02, 0.05), (0.05, 1.0)]

# Memory gate for the deferred grade
MIN_MEM_AVAILABLE_MB = 1536
