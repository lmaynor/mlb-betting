"""Fair-value sources. The executor is FAIR-AGNOSTIC: the engine owns
game-state tracking (score, clock, possession) and the entry/exit gates;
a FairSource owns only the win-probability math and the pregame anchor.

Interface contract:
  - on_book(gid, side, bid, ask, snap_t, game_state, tip_t):
        called for every ingested book snapshot; the source maintains
        whatever pregame anchor it needs (desk rule: last mid seen
        while the game is 'pre', or any snapshot stamped before tip).
  - evaluate(ctx) -> FairQuote | None:
        called by the engine for every qualifying play (scoring or
        turnover, period >= 3). Return a FairQuote when the play moves
        the source's WP by at least its qualification threshold, else
        None. ctx carries pre/post state from the engine's tracker.
  - anchor_of(gid, side) -> float | None (for logging).

AnchoredSternFair is tonight's paper-desk fair, verbatim:
  WP(D,t,p) = Phi( (D + 0.57*p_home) / (13.5 * sqrt(t/2880)) )
  fair(side) = clamp(anchor_mid(side) + (WP_side(now) - 0.5), 0.01, 0.99)
(the Stage 0 audit measuring stick; see nba_paper_desk.py header).

LearnedWPFair is the adapter point for wp_model_artifact.joblib. The
artifact's predict path is batch-oriented over build_states() frames
(wp_model.py), which does not yet map onto a streaming per-play context;
the Dec 2-4 engine build owns that mapping. Until then evaluate()
raises NotImplementedError rather than guessing at features.
"""
import math
from dataclasses import dataclass, field

POSS_PTS = 0.57
SIGMA48 = 13.5


def phi(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def stern_wp(D, t, p_home):
    """Stage 0 audit measuring stick, verbatim from nba_paper_desk.py."""
    if t <= 5:
        if D > 0:
            return 1.0
        if D < 0:
            return 0.0
        return 0.5
    return phi((D + POSS_PTS * p_home) / (SIGMA48 * math.sqrt(t / 2880.0)))


@dataclass
class PlayContext:
    gid: str
    play: dict                 # raw ESPN play row
    period: int
    d_pre: int                 # home margin before the play
    d_post: int                # home margin after the play
    t_rem: float               # seconds remaining (desk convention)
    p_pre: int                 # possession before, home perspective (+1/-1/0)
    p_post: int                # possession after
    is_score: bool
    is_to: bool


@dataclass
class FairQuote:
    side: str                  # 'home' | 'away' — the side whose WP jumped up
    fair: float                # fair price for that side's YES, 0..1
    dwp_c: float               # WP jump in cents (signed, home perspective)
    wp_pre: float
    wp_post: float
    detail: dict = field(default_factory=dict)


class FairSource:
    name = "abstract"

    def on_book(self, gid, side, bid, ask, snap_t, game_state, tip_t):
        pass

    def evaluate(self, ctx):
        raise NotImplementedError

    def anchor_of(self, gid, side):
        return None


class AnchoredSternFair(FairSource):
    name = "anchored-stern (paper desk fair)"

    def __init__(self, qual_dwp_c=5.0):
        self.qual = qual_dwp_c / 100.0
        self.anchors = {}      # gid -> {"home": mid|None, "away": mid|None}

    def on_book(self, gid, side, bid, ask, snap_t, game_state, tip_t):
        a = self.anchors.setdefault(gid, {"home": None, "away": None})
        if (tip_t is not None and snap_t < tip_t) or \
           (tip_t is None and game_state == "pre"):
            a[side] = round((bid + ask) / 2.0, 4)

    def anchor_of(self, gid, side):
        return self.anchors.get(gid, {}).get(side)

    def fair_now(self, gid, side, wp_home):
        anchor = self.anchor_of(gid, side)
        if anchor is None:
            return None
        wp_side = wp_home if side == "home" else 1.0 - wp_home
        return max(0.01, min(0.99, anchor + (wp_side - 0.5)))

    def evaluate(self, ctx):
        wpre = stern_wp(ctx.d_pre, ctx.t_rem, ctx.p_pre)
        wpost = stern_wp(ctx.d_post, ctx.t_rem, ctx.p_post)
        dwp = wpost - wpre
        if abs(dwp) < self.qual:
            return None
        side = "home" if dwp > 0 else "away"
        fair = self.fair_now(ctx.gid, side, wpost)
        if fair is None:
            # Signal exists but cannot be priced (no anchor). The engine
            # logs this as a NO_ANCHOR skip, matching the desk.
            return FairQuote(side=side, fair=None, dwp_c=round(dwp * 100, 2),
                             wp_pre=wpre, wp_post=wpost,
                             detail={"no_anchor": True})
        return FairQuote(side=side, fair=fair, dwp_c=round(dwp * 100, 2),
                         wp_pre=wpre, wp_post=wpost)


class LearnedWPFair(FairSource):
    """Adapter point for the learned WP model (wp_model_artifact.joblib).

    NOT WIRED: the artifact predicts over batch build_states() frames;
    the streaming feature mapping is Dec 2-4 engine work. Constructing
    this source is allowed (so config can name it), but evaluate()
    refuses rather than fabricating a fair.
    """
    name = "learned-wp (NOT WIRED — Dec 2-4 engine)"

    def __init__(self, artifact_path=None):
        self.artifact_path = artifact_path

    def evaluate(self, ctx):
        raise NotImplementedError(
            "LearnedWPFair: streaming feature mapping for "
            "wp_model_artifact.joblib lands with the Dec 2-4 engine; "
            "use AnchoredSternFair until then.")
