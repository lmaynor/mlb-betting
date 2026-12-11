"""Rung pricing for the tweet drafter: alt-line probabilities from a
family's sanctioned count distribution.

The books post a full alt-line ladder for most player props (a dozen
or more rungs per player on the BestBook tape). Our count models do
not produce a probability for one line; they produce a distribution
over the count, and the distribution prices every rung independently
of the books (standing doctrine: alt lines are priced off our own
distribution, never off the book's ladder or a market-implied
distribution). This module is that pricing step:

  sanctioned count distribution (per player, per family, per slate)
    -> the model's probability for EVERY rung on the ladder, both
       sides, in the exact fields a drafter.Pick consumes.

Distribution forms supported (the forms our fitted families use):
  - "negbin_mixture": a weighted mixture of NegBin(mu_j, alpha)
    components over minutes-scenario nodes. This is the REB-v2 form
    (54 nodes: 3 T2 minutes regimes x foul branch x 9 Gauss-Hermite
    nodes) and the MOD-AST-v2 / MOD-3PM-v2 form (Gauss-Hermite over
    the T2 minutes mixture, mu = rate36 * minutes / 36 per node).
    Var(Y | node) = mu + alpha * mu^2, r = 1 / alpha.
  - "negbin": a single NegBin(mu, alpha).
  - "pmf": an explicit probability mass function over counts 0..K.

Calibration: each family sanctions its probability through a map on
the logit scale, fit out-of-fold by that family:
  - "platt": z = a + b * logit(p)            (MOD-REB-v2)
  - "hinge": z = a + b * logit(p) + c * max(logit(p), 0)
                                             (MOD-AST-v2, MOD-3PM-v2)
The map is applied to each side's raw distribution probability, the
same way the family applies it to its main-line side probability.
One convention flag: REB-v2's own grading treats the under side as
the complement of the calibrated over probability (fit_grade.grade's
side_split), so bank entries for rebounds carry
"complement_under": true and the under probability is
1 - cal(P(Y > L)) - P(Y = L), with the push mass taken raw. For
half-point lines the push term is zero and this is exactly
1 - cal(P(Y > L)).

Where distributions come from: a per-slate bank file,
distribution_bank/<slate>.json, written by whichever lane owns the
family's per-slate scoring (the REB-v2 row-builder, the AST/3PM slate
scorer). Schema:

  {"slate": "YYYY-MM-DD", "generated_by": "<lane>",
   "families": {"rebounds": {"players": {"<box-master name>": {
       "kind": "negbin_mixture", "mu_nodes": [...], "w_nodes": [...],
       "alpha": 0.0241,
       "calibration": {"type": "platt", "a": -0.0545, "b": 0.3283},
       "complement_under": true,
       "projection": 8.4, "lane": "MOD-REB-v2"}}}}}

No bank entry for a player means no sanctioned distribution, and the
caller must let the pick stop at the eligibility gate
(no_sanctioned_probability). This module never invents a distribution
from prices: there is deliberately no constructor that takes a line,
a price, or a panel probability as a distribution input.

Volume control for the queue lives here too: cap_rung_drafts keeps,
per player + market + side, the single best rung by edge, plus a
second rung on the same side only when it also completed and its
price differs materially from the best rung's (implied probability at
least MATERIAL_IMPLIED_GAP apart). Everything returned is ranked by
edge against each rung's own price.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy.special import expit, logit
from scipy.stats import nbinom

HERE = Path(__file__).parent
BANK_DIR = HERE / "distribution_bank"
EPS = 1e-6
PMF_TAIL = 1e-12          # truncate a constructed pmf below this tail mass
PMF_MAX_COUNT = 250       # hard cap on the count support
MATERIAL_IMPLIED_GAP = 0.03   # "materially different prices": 3pp of implied


# ---------------------------------------------------------------------
# Calibration maps (family-sanctioned, fit out-of-fold by the family)
# ---------------------------------------------------------------------

def calibrate_prob(p: float, calibration: dict | None) -> float:
    """Apply a family's logit-scale calibration map to a probability."""
    if calibration is None:
        return float(p)
    p = min(max(float(p), EPS), 1.0 - EPS)
    x = float(logit(p))
    ctype = calibration.get("type")
    if ctype == "platt":
        z = calibration["a"] + calibration["b"] * x
    elif ctype == "hinge":
        z = calibration["a"] + calibration["b"] * x \
            + calibration["c"] * max(x, 0.0)
    else:
        raise ValueError(f"unknown calibration type: {ctype!r}")
    return float(expit(z))


# ---------------------------------------------------------------------
# The distribution object
# ---------------------------------------------------------------------

def _nb_pmf(mu: float, alpha: float, kmax: int) -> np.ndarray:
    r = 1.0 / alpha
    return nbinom.pmf(np.arange(kmax + 1), r, r / (r + mu))


def _support_for(mu_max: float, alpha: float) -> int:
    """Smallest support cap whose NegBin tail above it is < PMF_TAIL."""
    kmax = int(mu_max + 10)
    while kmax < PMF_MAX_COUNT:
        r = 1.0 / alpha
        if float(nbinom.sf(kmax, r, r / (r + mu_max))) < PMF_TAIL:
            return kmax
        kmax += 10
    return PMF_MAX_COUNT


@dataclass
class CountDistribution:
    """A player's sanctioned count distribution for one family/slate.

    pmf[k] = P(Y = k) for k = 0..len(pmf)-1 (raw, uncalibrated).
    calibration is applied per side probability in prob_side, exactly
    as the owning family applies it to its main-line probability.
    """

    pmf: np.ndarray
    family: str
    lane: str
    calibration: dict | None = None
    complement_under: bool = False
    projection: float | None = None   # lane's published stat projection
    source: str = ""                  # where this distribution came from

    def __post_init__(self):
        self.pmf = np.asarray(self.pmf, dtype=float)
        total = float(self.pmf.sum())
        if not (0.999 <= total <= 1.001):
            raise ValueError(f"pmf sums to {total}, not 1")
        self.pmf = self.pmf / total
        self._cdf = np.cumsum(self.pmf)

    # -- constructors --------------------------------------------------

    @classmethod
    def from_pmf(cls, pmf, **kw) -> "CountDistribution":
        return cls(pmf=np.asarray(pmf, dtype=float), **kw)

    @classmethod
    def from_negbin(cls, mu: float, alpha: float, **kw) -> "CountDistribution":
        kmax = _support_for(mu, alpha)
        return cls(pmf=_nb_pmf(mu, alpha, kmax), **kw)

    @classmethod
    def from_negbin_mixture(cls, mu_nodes, w_nodes, alpha: float,
                            **kw) -> "CountDistribution":
        mu_nodes = np.asarray(mu_nodes, dtype=float)
        w_nodes = np.asarray(w_nodes, dtype=float)
        if mu_nodes.shape != w_nodes.shape:
            raise ValueError("mu_nodes and w_nodes shapes differ")
        if float(w_nodes.sum()) <= 0:
            raise ValueError("mixture weights sum to zero")
        w_nodes = w_nodes / float(w_nodes.sum())
        kmax = _support_for(float(mu_nodes.max()), alpha)
        ks = np.arange(kmax + 1)
        r = 1.0 / alpha
        pmf = np.zeros(kmax + 1)
        for mu, w in zip(mu_nodes, w_nodes):
            if w <= 0:
                continue
            pmf += w * nbinom.pmf(ks, r, r / (r + float(mu)))
        return cls(pmf=pmf, **kw)

    @classmethod
    def from_bank_entry(cls, family: str, entry: dict) -> "CountDistribution":
        kw = {
            "family": family,
            "lane": str(entry.get("lane", "")),
            "calibration": entry.get("calibration"),
            "complement_under": bool(entry.get("complement_under", False)),
            "projection": entry.get("projection"),
            "source": str(entry.get("source", "distribution bank")),
        }
        kind = entry.get("kind")
        if kind == "pmf":
            return cls.from_pmf(entry["pmf"], **kw)
        if kind == "negbin":
            return cls.from_negbin(float(entry["mu"]), float(entry["alpha"]), **kw)
        if kind == "negbin_mixture":
            return cls.from_negbin_mixture(
                entry["mu_nodes"], entry["w_nodes"], float(entry["alpha"]), **kw)
        raise ValueError(f"unknown distribution kind: {kind!r}")

    # -- raw probabilities ----------------------------------------------

    @property
    def mean(self) -> float:
        return float(np.dot(self.pmf, np.arange(len(self.pmf))))

    def prob_exact(self, k: int) -> float:
        if 0 <= k < len(self.pmf):
            return float(self.pmf[k])
        return 0.0

    def prob_over_raw(self, line: float) -> float:
        """P(Y > line), raw. For a half-point line this is the
        survival function at the integer below the line."""
        k = math.floor(line)
        if k < 0:
            return 1.0
        if k >= len(self._cdf):
            return 0.0
        return float(1.0 - self._cdf[k])

    def prob_under_raw(self, line: float) -> float:
        """P(Y < line), raw."""
        k = math.ceil(line) - 1
        if k < 0:
            return 0.0
        if k >= len(self._cdf):
            return 1.0
        return float(self._cdf[k])

    def prob_push_raw(self, line: float) -> float:
        """P(Y = line): nonzero only for integer lines."""
        if abs(line - round(line)) > 1e-9:
            return 0.0
        return self.prob_exact(int(round(line)))

    # -- sanctioned (calibrated) side probabilities ---------------------

    def prob_side(self, line: float, side: str) -> float:
        """The family's sanctioned probability that this side wins at
        this rung. This is the number a drafter.Pick carries."""
        if side == "over":
            return calibrate_prob(self.prob_over_raw(line), self.calibration)
        if side == "under":
            if self.complement_under:
                return (1.0
                        - calibrate_prob(self.prob_over_raw(line), self.calibration)
                        - self.prob_push_raw(line))
            return calibrate_prob(self.prob_under_raw(line), self.calibration)
        raise ValueError(f"side must be over or under, got {side!r}")

    def ladder(self, lines) -> dict[float, dict[str, float]]:
        """Sanctioned probabilities for every rung: {line: {side: p}}."""
        return {
            float(line): {
                "over": self.prob_side(float(line), "over"),
                "under": self.prob_side(float(line), "under"),
            }
            for line in lines
        }


# ---------------------------------------------------------------------
# The per-slate distribution bank
# ---------------------------------------------------------------------

def load_distribution_bank(slate: str, bank_dir: Path = BANK_DIR) -> dict:
    """{family: {player_lower: CountDistribution}} for a slate.

    A missing bank file is not an error: it means no lane has banked
    a sanctioned distribution for the slate, and every rung stops at
    the eligibility gate. A malformed entry raises: a bank that
    exists but cannot be read must not silently read as "no
    distribution" (that would hide a broken scorer behind the gate).
    """
    path = Path(bank_dir) / f"{slate}.json"
    if not path.exists():
        return {}
    raw = json.loads(path.read_text())
    out: dict[str, dict[str, CountDistribution]] = {}
    for family, fam in (raw.get("families") or {}).items():
        players: dict[str, CountDistribution] = {}
        for name, entry in (fam.get("players") or {}).items():
            dist = CountDistribution.from_bank_entry(family, entry)
            dist.source = f"distribution bank {path.name} ({raw.get('generated_by', 'unknown lane')})"
            players[str(name).lower()] = dist
        out[family] = players
    return out


def distribution_for(bank: dict, family: str, player_name: str) -> CountDistribution | None:
    """The sanctioned distribution for one player/family, or None."""
    fam = bank.get(family)
    if not fam:
        return None
    return fam.get(str(player_name).lower())


# ---------------------------------------------------------------------
# Pick-field pricing for one rung
# ---------------------------------------------------------------------

@dataclass
class RungPrice:
    """Everything a drafter.Pick needs for one rung of one ladder."""

    line: float
    side: str
    probability: float                 # the pick's claimed probability
    model_probability: float           # the family's own probability
    projection: float | None = None    # the distribution's mean
    panel_prob: float | None = None    # blend families: consensus at this rung
    blend_weight: float | None = None  # blend families: the sanctioned weight


def price_rung(dist: CountDistribution, family: str, line: float, side: str,
               panel_prob: float | None = None,
               blend_weight: float | None = None) -> RungPrice:
    """Price one rung off the distribution. For blend families
    (assists, threes) the claimed probability is the stated blend of
    the model's rung probability and the cross-book panel probability
    AT THIS RUNG (the tape snapshot's panel for this exact line), at
    the weight the family earned. The panel is a blend input, never
    a distribution input: the model half comes only from the
    distribution."""
    model_p = dist.prob_side(line, side)
    projection = dist.projection if dist.projection is not None else dist.mean
    if blend_weight is None:
        return RungPrice(line=line, side=side, probability=model_p,
                         model_probability=model_p, projection=projection)
    if panel_prob is None:
        raise ValueError(
            f"{family} rung pricing needs the panel probability at the rung "
            "to form the stated blend"
        )
    blended = blend_weight * model_p + (1.0 - blend_weight) * panel_prob
    return RungPrice(line=line, side=side, probability=blended,
                     model_probability=model_p, projection=projection,
                     panel_prob=panel_prob, blend_weight=blend_weight)


# ---------------------------------------------------------------------
# Queue volume control over completed rung drafts
# ---------------------------------------------------------------------

@dataclass
class CompletedRung:
    """One completed, self-checked rung draft, with its own price."""

    player: str
    market: str
    side: str
    line: float
    edge_pp: float        # model probability minus implied, in points
    implied: float        # implied probability of the rung's own price
    payload: object = field(default=None)   # the (pick, draft) pair


def cap_rung_drafts(completed: list[CompletedRung],
                    material_implied_gap: float = MATERIAL_IMPLIED_GAP
                    ) -> list[CompletedRung]:
    """Per player + market + side: keep the best rung by edge, plus a
    second rung on the same side only when it also completed and its
    price differs materially from the best rung's (implied probability
    at least material_implied_gap apart). At most 2 per side, ever.
    Returns the kept drafts ranked by edge, best first."""
    groups: dict[tuple, list[CompletedRung]] = {}
    for c in completed:
        groups.setdefault((c.player, c.market, c.side), []).append(c)
    kept: list[CompletedRung] = []
    for group in groups.values():
        group.sort(key=lambda c: c.edge_pp, reverse=True)
        best = group[0]
        kept.append(best)
        for cand in group[1:]:
            if abs(cand.implied - best.implied) >= material_implied_gap:
                kept.append(cand)
                break
    kept.sort(key=lambda c: c.edge_pp, reverse=True)
    return kept
