"""OPS-186 NHL Points thick model — frozen config (mirrors PREREG.md).

Changing anything here after Dec 10, 2026 requires a new preregistration.
"""
from datetime import date

# Windows (frozen)
FIT_START, FIT_END = date(2022, 10, 1), date(2025, 6, 30)
DEV_START, DEV_END = date(2025, 10, 1), date(2026, 1, 31)
HOLDOUT_START, HOLDOUT_END = date(2026, 2, 1), date(2026, 4, 15)

# Data paths (data never enters git)
NHLROOT = "~/workspace/beezy/res07-work/data/nhlroot"
SKATER_MASTER = NHLROOT + "/NHL/skater_boxscores_master.csv"
GAMES_MASTER = NHLROOT + "/NHL/games_master.csv"
BP_POINTS_DIR = NHLROOT + "/bp/points"
BESTBOOK_TAPE = "~/workspace/beezy/live-odds-measurement/bestbook_books.jsonl"

# Panel rules (PREREG: OPS-185 real-book framework, Q5 formalization)
MIN_INDEPENDENT_BOOKS = 2
BOOK_KIND_REQUIRED = "book"
SKIN_FAMILIES = {  # shared-feed skins collapse to one vote (extend on evidence)
    "betmgm": "mgm", "borgata": "mgm",
    "draftkings": "dk",
    "fanduel": "fd",
    "caesars": "czr", "williamhill": "czr",
}

# Bars (frozen)
BAR_NAIVE_GAIN = 0.008        # paired LL gain vs naive baseline, CI < 0
BAR_MOD38_GAIN = 0.002        # paired LL gain vs MOD-38 arm, CI upper < 0
BAR_ALT_NONINFERIORITY = 0.001
BAR_POP_ECE = 0.007
BAR_LINED_ECE = 0.012
BAR_SLOPE_LO, BAR_SLOPE_HI = 0.95, 1.05
BAR_BIAS_PP = 0.0075
BAR_BUCKET_BIAS_PP = 0.015
MIN_DEV_LINED_N = 5000
MIN_HOLDOUT_LINED_N = 4000
RUNGS = (0.5, 1.5, 2.5, 3.5)

# Memory gate for the deferred grade
MIN_MEM_AVAILABLE_MB = 1536
