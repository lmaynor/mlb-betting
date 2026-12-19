"""Same-game parlays (SGP) and same-game parlay groups: 2-3 legs on ONE game, priced together via a bivariate-normal latent.

Model: one game is a bivariate normal over (home margin M, game total T). Standardized latents
u = (M - mu_m) / sigma_m, v = (T - mu_t) / sigma_t have signed correlation rho. Every game-line leg
event is a half-line on u (spread, moneyline) or v (total), so any subset of 2 or 3 game-line legs on
a game prices by rectangle integration under the bivariate normal CDF (`bvn_cdf`).

* Correlation magnitude uses the OPS-157 curve (`rules.sgp_latent_rho`, clamped to [0, 0.30] for ncaaf;
  organiser override `sgp_rho_bp` or sport default for ncaab). Moneyline correlation is derived
  automatically from the same latent (no flat 0.05 anymore).
* Sign of rho: + when the home team is favourite (Lh < 0), - when the away team is favourite (Lh > 0),
  and read off the moneyline when Lh == 0 or no spread is quoted.
* Legs in a same-game group must sit on the MAIN lines only (no alt lines), with distinct markets and
  two-sided board quotes.
* A ticket containing any same-game group is quoted by the server (`ticket_price`), stored with its
  `group_model`, and cashes out under the same latent: `group_conditions_held` refits the latent to the
  current board and reads each threshold at the line the player holds. Pushed / voided legs drop out and
  survivors reprice from the stored `group_model`.
"""
from __future__ import annotations

import math
from statistics import NormalDist

from contest.altlines import prob_to_american
from contest.odds import OPPOSITE, american_to_decimal, devig
from contest.rules import ContestRules

_N = NormalDist()
_EPS = 1e-6
ALLOWED = ({"spread", "total"}, {"ml", "total"})
_GAME_MARKETS = frozenset({"spread", "ml", "total"})


def bvn_cdf(a: float, b: float, rho: float, steps: int = 2000) -> float:
    """P(Z1 < a, Z2 < b) for standard normals with correlation rho: Simpson's rule on  int_{-8}^{a} phi(x) Phi((b - rho x) / s) dx."""
    if a <= -8.0:
        return 0.0
    s = math.sqrt(max(1.0 - rho * rho, 1e-12))
    h = (a + 8.0) / steps
    total = 0.0
    for i in range(steps + 1):
        x = -8.0 + i * h
        f = math.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi) * _N.cdf((b - rho * x) / s)
        total += f if i in (0, steps) else (4.0 * f if i % 2 else 2.0 * f)
    return total * h / 3.0


def pair_ok(legs) -> bool:
    return len(legs) == 2 and legs[0].game_id == legs[1].game_id and {legs[0].market, legs[1].market} in ALLOWED


def derive_kind(legs) -> str:
    """The parlay-family kind a set of legs derives from its shape (OPS-161)."""
    legs = tuple(legs)
    if len(legs) <= 1:
        return "straight"
    games = {leg.game_id for leg in legs}
    if len(games) >= 2 and len(games) < len(legs):
        return "sgpx"
    if len(games) == 1 and len(legs) == 2 and {leg.market for leg in legs} in ({"spread", "total"}, {"ml", "total"}):
        return "sgp"
    return "parlay"


def leg_probability(leg, board) -> float | None:
    """De-vigged probability that `leg` wins on the current board, or None when the board has no two-sided price for it."""
    q, o = board.get((leg.game_id, leg.market, leg.side)), board.get((leg.game_id, leg.market, OPPOSITE[leg.side]))
    if q is None or o is None:
        return None
    return devig(q.price, o.price)


def _clamp_prob(p: float) -> float:
    return min(max(p, _EPS), 1.0 - _EPS)


def _clamp_z(z: float) -> float:
    return min(max(z, -8.0), 8.0)


def group_conditions(legs, board, rules: ContestRules) -> dict | None:
    """Build the latent (margin, total) rectangle conditions for 2-3 distinct main-line legs on one game."""
    legs = tuple(legs)
    if not (2 <= len(legs) <= 3):
        return None
    game_ids = {leg.game_id for leg in legs}
    if len(game_ids) != 1:
        return None
    game_id = int(next(iter(game_ids)))
    markets = [leg.market for leg in legs]
    if len(set(markets)) != len(markets) or any(m not in _GAME_MARKETS for m in markets):
        return None

    for leg in legs:
        if leg.side not in OPPOSITE:
            return None
        q = board.get((game_id, leg.market, leg.side))
        o = board.get((game_id, leg.market, OPPOSITE[leg.side]))
        if q is None or o is None or q.line != leg.line:
            return None

    q_sh = board.get((game_id, "spread", "home"))
    q_sa = board.get((game_id, "spread", "away"))
    q_mh = board.get((game_id, "ml", "home"))
    q_ma = board.get((game_id, "ml", "away"))
    q_ov = board.get((game_id, "total", "over"))
    q_un = board.get((game_id, "total", "under"))

    has_spread = q_sh is not None and q_sa is not None and q_sh.line is not None
    has_ml = q_mh is not None and q_ma is not None
    has_total = q_ov is not None and q_un is not None and q_ov.line is not None

    p_home_ml = _clamp_prob(devig(q_mh.price, q_ma.price)) if has_ml else None
    t_cover: float | None = None
    u0: float | None = None
    if has_spread:
        sigma_m = rules.cashout_sigma("spread")
        p_home_cover = _clamp_prob(devig(q_sh.price, q_sa.price))
        t_cover = _N.inv_cdf(1.0 - p_home_cover)
        Lh = float(q_sh.line)
        u0 = t_cover + Lh / sigma_m
    elif p_home_ml is not None:
        u0 = _N.inv_cdf(1.0 - p_home_ml)

    t_tot: float | None = None
    if has_total:
        p_over = _clamp_prob(devig(q_ov.price, q_un.price))
        t_tot = _N.inv_cdf(1.0 - p_over)

    if has_spread and has_total:
        mag = rules.sgp_latent_rho(abs(float(q_sh.line)), float(q_ov.line))
    else:
        mag = rules.sgp_rho("spread")

    if has_spread and float(q_sh.line) < 0:
        sign = 1.0
    elif has_spread and float(q_sh.line) > 0:
        sign = -1.0
    elif p_home_ml is not None:
        sign = 1.0 if p_home_ml > 0.5 else -1.0
    else:
        sign = 1.0
    rho = float(sign * mag)

    model_legs = []
    for leg in legs:
        if leg.market == "spread":
            if t_cover is None:
                return None
            lo, hi = (float(t_cover), None) if leg.side == "home" else (None, float(t_cover))
            axis = "margin"
        elif leg.market == "ml":
            if u0 is None:
                return None
            lo, hi = (float(u0), None) if leg.side == "home" else (None, float(u0))
            axis = "margin"
        else:
            if t_tot is None:
                return None
            lo, hi = (float(t_tot), None) if leg.side == "over" else (None, float(t_tot))
            axis = "total"
        model_legs.append({"market": str(leg.market), "side": str(leg.side), "axis": axis, "lo": lo, "hi": hi})

    return {"game_id": game_id, "rho": rho, "legs": model_legs}


def group_conditions_held(legs, board, rules: ContestRules, sigma_scale: float = 1.0) -> dict | None:
    """The group_conditions latent refit to the current board, with thresholds read at the lines the player HOLDS.

    Placement conditions demand each leg sit on the board's current main line; a held leg was on the main line when
    bought, but the board may have moved since. The latent anchors (t_cover, u0, t_tot) and rho come from the CURRENT
    board exactly as group_conditions builds them; a held spread/total line then shifts its threshold by
    (current - held) / sigma in latent units, the same move leg_probability makes for a single leg. A moneyline leg
    has no line, so its threshold is u0 unchanged. Returns None on the same structural failures as group_conditions
    (not 2-3 legs, more than one game, repeated or non-game markets, a missing two-sided quote).

    `sigma_scale` (cash out of a LIVE game only) shrinks both sigmas toward the remaining game's variance:
    the latent then measures the rest of the game, not a fresh full game. Placement never passes it."""
    legs = tuple(legs)
    if not (2 <= len(legs) <= 3):
        return None
    game_ids = {leg.game_id for leg in legs}
    if len(game_ids) != 1:
        return None
    game_id = int(next(iter(game_ids)))
    markets = [leg.market for leg in legs]
    if len(set(markets)) != len(markets) or any(m not in _GAME_MARKETS for m in markets):
        return None

    for leg in legs:
        if leg.side not in OPPOSITE:
            return None
        q = board.get((game_id, leg.market, leg.side))
        o = board.get((game_id, leg.market, OPPOSITE[leg.side]))
        if q is None or o is None:
            return None

    q_sh = board.get((game_id, "spread", "home"))
    q_sa = board.get((game_id, "spread", "away"))
    q_mh = board.get((game_id, "ml", "home"))
    q_ma = board.get((game_id, "ml", "away"))
    q_ov = board.get((game_id, "total", "over"))
    q_un = board.get((game_id, "total", "under"))

    has_spread = q_sh is not None and q_sa is not None and q_sh.line is not None
    has_ml = q_mh is not None and q_ma is not None
    has_total = q_ov is not None and q_un is not None and q_ov.line is not None

    p_home_ml = _clamp_prob(devig(q_mh.price, q_ma.price)) if has_ml else None
    t_cover: float | None = None
    u0: float | None = None
    if has_spread:
        sigma_m = rules.cashout_sigma("spread") * sigma_scale
        p_home_cover = _clamp_prob(devig(q_sh.price, q_sa.price))
        t_cover = _N.inv_cdf(1.0 - p_home_cover)
        Lh = float(q_sh.line)
        u0 = t_cover + Lh / sigma_m
    elif p_home_ml is not None:
        u0 = _N.inv_cdf(1.0 - p_home_ml)

    t_tot: float | None = None
    if has_total:
        p_over = _clamp_prob(devig(q_ov.price, q_un.price))
        t_tot = _N.inv_cdf(1.0 - p_over)

    if has_spread and has_total:
        mag = rules.sgp_latent_rho(abs(float(q_sh.line)), float(q_ov.line))
    else:
        mag = rules.sgp_rho("spread")

    if has_spread and float(q_sh.line) < 0:
        sign = 1.0
    elif has_spread and float(q_sh.line) > 0:
        sign = -1.0
    elif p_home_ml is not None:
        sign = 1.0 if p_home_ml > 0.5 else -1.0
    else:
        sign = 1.0
    rho = float(sign * mag)

    sigma_m = rules.cashout_sigma("spread") * sigma_scale
    sigma_t = rules.cashout_sigma("total") * sigma_scale
    model_legs = []
    for leg in legs:
        if leg.market == "spread":
            if t_cover is None or leg.line is None or not has_spread:
                return None
            held_home = float(leg.line) if leg.side == "home" else -float(leg.line)
            thr = t_cover + (float(q_sh.line) - held_home) / sigma_m
            lo, hi = (thr, None) if leg.side == "home" else (None, thr)
            axis = "margin"
        elif leg.market == "ml":
            if u0 is None:
                return None
            lo, hi = (float(u0), None) if leg.side == "home" else (None, float(u0))
            axis = "margin"
        else:
            if t_tot is None or leg.line is None or not has_total:
                return None
            thr = t_tot + (float(leg.line) - float(q_ov.line)) / sigma_t
            lo, hi = (thr, None) if leg.side == "over" else (None, thr)
            axis = "total"
        model_legs.append({"market": str(leg.market), "side": str(leg.side), "axis": axis, "lo": lo, "hi": hi})

    return {"game_id": game_id, "rho": rho, "legs": model_legs}


def joint_prob(model_legs, rho: float) -> float:
    """Rectangle probability under the (u, v) bivariate normal with correlation `rho`."""
    lo_u, hi_u = -8.0, 8.0
    lo_v, hi_v = -8.0, 8.0
    for m in model_legs:
        lo, hi = m["lo"], m["hi"]
        if m["axis"] == "margin":
            if lo is not None:
                lo_u = max(lo_u, _clamp_z(float(lo)))
            if hi is not None:
                hi_u = min(hi_u, _clamp_z(float(hi)))
        elif m["axis"] == "total":
            if lo is not None:
                lo_v = max(lo_v, _clamp_z(float(lo)))
            if hi is not None:
                hi_v = min(hi_v, _clamp_z(float(hi)))
    if lo_u >= hi_u or lo_v >= hi_v:
        return 0.0
    p = (
        bvn_cdf(hi_u, hi_v, rho)
        - bvn_cdf(lo_u, hi_v, rho)
        - bvn_cdf(hi_u, lo_v, rho)
        + bvn_cdf(lo_u, lo_v, rho)
    )
    return max(0.0, min(1.0, p))


def _group_by_game(legs):
    by_game: dict[int, list] = {}
    for leg in legs:
        by_game.setdefault(int(leg.game_id), []).append(leg)
    return by_game


def build_group_model(legs, board, rules: ContestRules) -> tuple | None:
    """Build the tuple of group condition dicts for all games with 2+ legs, or None if invalid or no game repeats."""
    groups = []
    for g_legs in _group_by_game(legs).values():
        if len(g_legs) >= 2:
            gc = group_conditions(g_legs, board, rules)
            if gc is None:
                return None
            groups.append(gc)
    return tuple(groups) if groups else None


def ticket_price(legs, board, rules: ContestRules) -> int | None:
    """American price of a whole slip mixing same-game groups and singletons, or None if any group cannot be priced."""
    legs = tuple(legs)
    if not legs:
        return None
    by_game = _group_by_game(legs)
    has_group = any(len(g_legs) >= 2 for g_legs in by_game.values())
    if has_group and not rules.sgp_enabled:
        return None

    implied = 1.0
    for g_legs in by_game.values():
        if len(g_legs) == 1:
            implied *= 1.0 / float(american_to_decimal(g_legs[0].price))
        else:
            gc = group_conditions(g_legs, board, rules)
            if gc is None:
                return None
            joint = joint_prob(gc["legs"], gc["rho"])
            if not 0.01 <= joint <= 0.9:
                return None
            implied *= joint * (1.0 + rules.sgp_margin_bp / 10_000.0)
    return prob_to_american(min(implied, 0.985))


def sgp_price(legs, board, rules: ContestRules) -> int | None:
    """The contest's American price for a 2-leg SGP pair, or None when the pair cannot be priced."""
    legs = tuple(legs)
    if not rules.sgp_enabled or not pair_ok(legs):
        return None
    return ticket_price(legs, board, rules)
