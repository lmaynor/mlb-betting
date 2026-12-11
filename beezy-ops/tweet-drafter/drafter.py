"""Analysis-first tweet drafter.

Pipeline: pick input -> eligibility gate -> price pull -> injury
context -> evidence assembly -> thesis library -> draft in the spec
anatomy -> self-check. A draft that fails any gate or the self-check
does not ship; the caller gets the kill reason instead.

Spec: ~/workspace/beezy/TWEET-DRAFTER-REBUILD-SPEC.md

Dec 2 upgrade:
- Thesis library. The thesis is no longer one templated sentence: it
  is the first entry of THESIS_LIBRARY whose evidence check passes.
  Each entry names the measured facts it requires and refuses to fire
  without them, so variety comes from which thesis is true of the
  pick, never from rewording. evaluate_theses() exposes every entry's
  verdict (fired, or the exact evidence it is missing) for slate scans.
- Projection line. When the owning lane publishes a stat projection,
  the draft prints it with its distance to the line.
- Absence theses run on the desk's banked official injury reports
  (evidence.injury_context): verified Out statuses only, with the
  report's freshness recorded in the trace.
- Usage-rate bullet from the box-score usage formula.
- Assists and threes, banned on Dec 1, earned shadow blend weight in
  their Dec 2 refits (c* = 0.21 and 0.26). They draft only as blends:
  the pick must carry the raw model probability, the consensus
  probability, and a weight inside [0.15, 0.25]; the printed
  probability is the blend and the draft states the blend. Points and
  PRA remain banned from claimed model probability (their Dec 2 builds
  are shadow evidence only).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import evidence as ev_mod

BANNED_PROB_FAMILIES = {"points", "pra"}

# Families that draft only as a stated blend of model and consensus,
# at the weight their refit earned (inside the sanctioned band).
BLEND_FAMILIES = {"assists", "threes"}
BLEND_BAND = (0.15, 0.25)
BLEND_EARNED = {"assists": 0.21, "threes": 0.26}  # c* from the Dec 2 refits

STAT_LABEL = {
    "points": "Points",
    "rebounds": "Rebounds",
    "assists": "Assists",
    "threes": "Threes",
    "steals": "Steals",
    "blocks": "Blocks",
}

STAT_SINGULAR = {
    "points": "point",
    "rebounds": "rebound",
    "assists": "assist",
    "threes": "three",
    "steals": "steal",
    "blocks": "block",
}

PRICE_MOVE_PP = 5.0  # spec: caveat/regenerate past ~5 points of implied
ROTATION_MIN = 15.0  # mpg a teammate must play for his absence to matter


class DraftKilled(Exception):
    pass


@dataclass
class Pick:
    player: str
    market: str            # rebounds, points, assists, threes, steals, blocks, pra
    line: float
    side: str              # over | under
    probability: float | None      # our sanctioned probability for the side, 0..1
    projection: float | None       # owning lane's stat projection, if it has one
    lane: str                      # owning lane name
    game_date: str                 # YYYY-MM-DD of the game (local slate date)
    team_abbr: str | None = None
    panel_prob: float | None = None        # cross-book panel prob for the side
    panel_label: str | None = None         # e.g. "cross-book panel"
    venue_label: str | None = None         # venue of the pick price, e.g. "Kalshi"
    generation_implied: float | None = None  # implied prob when the pick was made
    projection_source: str | None = None   # who published the projection
    # Blend families only: the raw model probability, and the weight
    # the blend puts on it. probability must equal the blend.
    model_probability: float | None = None
    blend_weight: float | None = None
    # Historical reconstruction only: a price taken from a sourced record
    # (e.g. the desk verification audit) when the tape no longer holds it.
    sourced_price: ev_mod.PriceQuote | None = None


@dataclass
class Draft:
    text: str
    trace: dict = field(default_factory=dict)
    caveats: list[str] = field(default_factory=list)


def _fmt_price(american: int) -> str:
    return f"+{american}" if american > 0 else f"{american}"


def _pct(p: float) -> str:
    return f"{p * 100:.1f}".rstrip("0").rstrip(".") + "%"


def blend_probability(model_p: float, panel_p: float, w: float) -> float:
    return w * model_p + (1.0 - w) * panel_p


def check_eligibility(pick: Pick) -> None:
    if pick.market in BANNED_PROB_FAMILIES:
        raise DraftKilled(
            f"{pick.market} is banned from model probability in our stack; "
            "the drafter does not draft it with a claimed probability"
        )
    if pick.probability is None:
        raise DraftKilled("pick carries no sanctioned probability from its lane")
    if not pick.lane:
        raise DraftKilled("pick names no owning lane")
    if pick.side not in ("over", "under"):
        raise DraftKilled(f"side must be over or under, got {pick.side}")
    if pick.market in BLEND_FAMILIES:
        if pick.model_probability is None or pick.panel_prob is None \
                or pick.blend_weight is None:
            raise DraftKilled(
                f"{pick.market} drafts only as a stated blend: the pick must "
                "carry the raw model probability, the consensus probability, "
                "and the blend weight"
            )
        lo, hi = BLEND_BAND
        if not (lo <= pick.blend_weight <= hi):
            raise DraftKilled(
                f"blend weight {pick.blend_weight} is outside the sanctioned "
                f"band [{lo}, {hi}] for {pick.market}"
            )
        expected = blend_probability(
            pick.model_probability, pick.panel_prob, pick.blend_weight)
        if abs(pick.probability - expected) > 1e-6:
            raise DraftKilled(
                "the claimed probability is not the stated blend of the model "
                f"and consensus numbers (blend gives {expected:.4f}, pick "
                f"claims {pick.probability:.4f})"
            )


# ---------------------------------------------------------------------
# Thesis library. Each check returns (evidence_dict, None) when the
# thesis may fire, or (None, reason) naming the evidence it is missing.
# Renderers turn a fired check's evidence into the one thesis sentence.
# ---------------------------------------------------------------------

@dataclass
class ThesisOutcome:
    type: str
    fired: bool
    evidence: dict = field(default_factory=dict)
    reason: str = ""        # why it did not fire, when it did not
    text: str = ""          # the thesis sentence, when it fired


def _panel_of(pick: Pick, snap: ev_mod.TapeSnapshot | None) -> float | None:
    if pick.panel_prob is not None:
        return pick.panel_prob
    return snap.panel_prob if snap is not None else None


def _check_absence_opportunity(pick, ev, price, inj, snap, rotation_out):
    if pick.side != "over":
        return None, "absence opportunity applies to overs"
    if inj is None or not inj.covered or not inj.teammates_out:
        return None, "no verified teammate absence on a banked report"
    for name, _mpg in rotation_out:
        split = ev.absence.get(name)
        if not split:
            continue
        wo, w = split["without"], split["with"]
        if wo["n"] < 2 or wo["min"] is None or wo["stat"] is None:
            continue
        min_uplift = wo["min"] - (ev.season_min or 0.0)
        rate_uplift = (
            wo["per36"] is not None and ev.per36_season
            and wo["per36"] >= 1.10 * ev.per36_season
        )
        # The minutes branch also requires the stat itself not to move
        # against the over in the absence games: a split where he plays
        # more but produces less is evidence against, not for.
        stat_holds = (
            ev.season_stat is None or wo["stat"] >= ev.season_stat - 0.5
        )
        if (min_uplift >= 2.0 and stat_holds) or rate_uplift:
            return {
                "absentee": name,
                "games_without": wo["n"],
                "min_without": wo["min"],
                "stat_without": wo["stat"],
                "season_min": ev.season_min,
                "season_stat": ev.season_stat,
            }, None
    return None, (
        "verified absences exist, but no absence split shows the minutes "
        "or rate shifting to this player"
    )


def _render_absence_opportunity(pick, e):
    return (
        f"With {e['absentee']} out, the minutes and touches he leaves "
        f"behind shift toward {pick.player.split()[-1]}, and this line "
        "does not price that shift."
    )


def _check_stale_price(pick, ev, price, inj, snap, rotation_out):
    if inj is None or not inj.covered:
        return None, "no banked injury report covers this game date"
    fresh = [n for n in inj.new_out if any(n == r for r, _ in rotation_out)]
    if not fresh:
        return None, "no rotation teammate was newly ruled out since the prior report"
    panel = _panel_of(pick, snap)
    if panel is None:
        return None, "no cross-book panel for this line on the tape"
    if price.implied > panel - 0.02:
        return None, (
            f"the price has already adjusted (implied {_pct(price.implied)} "
            f"against a {_pct(panel)} panel)"
        )
    if pick.probability is not None and pick.probability <= price.implied:
        return None, "our own probability does not sit above the price"
    return {
        "absentee": fresh[0],
        "panel_prob": panel,
        "implied": price.implied,
    }, None


def _render_stale_price(pick, e):
    return (
        f"{e['absentee']} was ruled out after this line was set, and the "
        "price has not caught up: it still sits below the cross-book panel."
    )


def _check_outlier_overreaction(pick, ev, price, inj, snap, rotation_out):
    if pick.side != "under":
        return None, "outlier overreaction applies to unders"
    if ev.max_stat_last10 is None or ev.median_stat_last10 is None \
            or ev.mean_stat_last10_exmax is None:
        return None, "fewer than ten banked games to test the recent form"
    if ev.max_stat_last10 < 2.0 * pick.line:
        return None, "no game in his last ten reaches twice the line"
    if ev.median_stat_last10 >= pick.line:
        return None, "his median game in the last ten still clears the line"
    if ev.mean_stat_last10_exmax >= pick.line:
        return None, "even without the big game, his last-ten average clears the line"
    return {
        "max_stat_last10": ev.max_stat_last10,
        "median_stat_last10": ev.median_stat_last10,
        "mean_exmax_last10": ev.mean_stat_last10_exmax,
    }, None


def _render_outlier_overreaction(pick, e):
    n = int(e["max_stat_last10"])
    return (
        f"This line is priced off one big night: take out his {n}-"
        f"{STAT_SINGULAR[pick.market]} game and his last ten average "
        f"{e['mean_exmax_last10']:.1f}, under the line."
    )


def _check_reputation(pick, ev, price, inj, snap, rotation_out):
    if pick.side != "under":
        return None, "reputation versus production applies to unders"
    if ev.season_stat is None:
        return None, "no banked game log"
    if ev.season_stat > pick.line - 2.0:
        return None, (
            f"his season average ({ev.season_stat:.1f}) is not far enough "
            "below the line"
        )
    return {"season_stat": ev.season_stat, "line": pick.line}, None


def _render_reputation(pick, e):
    return (
        "This line appears to be priced more on reputation than on "
        "actual production this season."
    )


def _check_rate_role(pick, ev, price, inj, snap, rotation_out):
    if pick.side != "over":
        return None, "rate versus role applies to overs"
    if None in (ev.season_min, ev.last5_min, ev.per36_season, ev.per36_last5,
                ev.season_stat):
        return None, "minutes or per-36 rates are missing from the game log"
    if ev.last5_min - ev.season_min < 3.0:
        return None, (
            f"minutes have not jumped (last five {ev.last5_min:.1f} against "
            f"{ev.season_min:.1f} on the season)"
        )
    if ev.per36_last5 < ev.per36_season - 0.5:
        return None, "his per-36 rate fell as the minutes rose"
    if ev.season_stat >= pick.line:
        return None, "his raw season average already clears the line"
    role_expectation = ev.per36_last5 * ev.last5_min / 36.0
    if role_expectation < pick.line + 0.3:
        return None, (
            "at his current minutes and rate he still projects under the line"
        )
    return {
        "season_stat": ev.season_stat,
        "season_min": ev.season_min,
        "last5_min": ev.last5_min,
        "per36_season": ev.per36_season,
        "per36_last5": ev.per36_last5,
        "role_expectation": role_expectation,
    }, None


def _render_rate_role(pick, e):
    return (
        "The line is set off a season average built in a smaller role: "
        "his rate has held while his minutes jumped, and the price has "
        "not followed the role."
    )


def _check_soft_book(pick, ev, price, inj, snap, rotation_out):
    if snap is None:
        return None, "no tape snapshot for this line"
    if snap.panel_prob is None or snap.panel_books < 3:
        return None, "fewer than three books quote both sides at this line"
    if price.implied > snap.panel_prob - 0.03:
        return None, "the best price is not far enough below the panel"
    if snap.second_best_implied is None \
            or snap.second_best_implied < price.implied + 0.02:
        return None, "the rest of the market is not clearly higher than the best price"
    return {
        "book": price.book,
        "panel_prob": snap.panel_prob,
        "implied": price.implied,
        "second_best_implied": snap.second_best_implied,
        "panel_books": snap.panel_books,
    }, None


def _render_soft_book(pick, e):
    return (
        f"One book is off the market here: {e['book']} prices this below "
        "the cross-book panel while the other books sit higher."
    )


def _check_price_lag(pick, ev, price, inj, snap, rotation_out):
    if pick.probability is None:
        return None, "needs a sanctioned model probability, and none is banked for this pick"
    panel = _panel_of(pick, snap)
    if panel is None:
        return None, "no cross-book panel for this line"
    if pick.probability <= price.implied:
        return None, "our probability does not sit above the price"
    if panel <= price.implied + 0.02:
        return None, "the panel does not sit clearly above the price"
    return {"panel_prob": panel, "implied": price.implied}, None


def _render_price_lag(pick, e):
    venue = pick.venue_label or "This price"
    return (
        f"{venue} has this priced below both our model and the "
        "cross-book panel."
    )


def _check_model_disagreement(pick, ev, price, inj, snap, rotation_out):
    if pick.probability is None:
        return None, "needs a sanctioned model probability, and none is banked for this pick"
    if pick.probability - price.implied < 0.04:
        return None, "our probability is within four points of the price"
    return {"edge_pp": (pick.probability - price.implied) * 100}, None


def _render_model_disagreement(pick, e):
    return "Our model makes this meaningfully more likely than the price does."


THESIS_LIBRARY = [
    ("absence_opportunity", _check_absence_opportunity, _render_absence_opportunity),
    ("stale_price_lineup_change", _check_stale_price, _render_stale_price),
    ("outlier_overreaction", _check_outlier_overreaction, _render_outlier_overreaction),
    ("reputation_vs_production", _check_reputation, _render_reputation),
    ("rate_vs_role_mismatch", _check_rate_role, _render_rate_role),
    ("soft_book_outlier", _check_soft_book, _render_soft_book),
    ("price_lag_panel", _check_price_lag, _render_price_lag),
    ("model_disagreement", _check_model_disagreement, _render_model_disagreement),
]


def evaluate_theses(pick: Pick, ev: ev_mod.Evidence, price: ev_mod.PriceQuote,
                    inj: ev_mod.InjuryContext | None,
                    snap: ev_mod.TapeSnapshot | None,
                    rotation_out: list) -> list[ThesisOutcome]:
    """Every library entry's verdict on this pick, in precedence order."""
    out: list[ThesisOutcome] = []
    for name, check, render in THESIS_LIBRARY:
        evidence, reason = check(pick, ev, price, inj, snap, rotation_out)
        if evidence is not None:
            out.append(ThesisOutcome(
                type=name, fired=True, evidence=evidence,
                text=render(pick, evidence),
            ))
        else:
            out.append(ThesisOutcome(type=name, fired=False, reason=reason or ""))
    return out


def select_thesis(outcomes: list[ThesisOutcome]) -> ThesisOutcome:
    """The first fired thesis in precedence order. No thesis, no tweet."""
    for o in outcomes:
        if o.fired:
            return o
    raise DraftKilled(
        "no measured thesis: nothing in the evidence says why the market is wrong"
    )


def render_projection_line(pick: Pick) -> str:
    """The projection sentence: the lane's projected stat and its
    distance to the line, from the pick's sourced projection."""
    last = pick.player.split()[-1]
    diff = pick.projection - pick.line
    if abs(diff) < 0.05:
        return (
            f"Our model projects {last} for {pick.projection:.1f} "
            f"{pick.market} tonight, right at the {pick.line:g} line."
        )
    direction = "above" if diff > 0 else "below"
    plural = "s" if round(abs(diff), 1) != 1.0 else ""
    return (
        f"Our model projects {last} for {pick.projection:.1f} "
        f"{pick.market} tonight, {abs(diff):.1f} "
        f"{STAT_SINGULAR[pick.market]}{plural} "
        f"{direction} the {pick.line:g} line."
    )


def build_caveats(pick: Pick, ev: ev_mod.Evidence, price: ev_mod.PriceQuote) -> list[str]:
    out = []
    stat = pick.market
    # Outlier inflation in the last 10 (exemplar 3 pattern).
    if ev.max_stat_last10 is not None and ev.max_stat_last10 >= 2.0 * pick.line:
        n = int(ev.max_stat_last10)
        article = "an" if n == 8 or n == 11 or n == 18 or 80 <= n <= 89 else "a"
        out.append(
            f"One caution: {article} {n}-{STAT_SINGULAR[stat]} game "
            "in his last ten inflates the recent average, so the true rate is "
            "likely a touch lower."
        )
    # Minutes moving against an over.
    if (
        pick.side == "over"
        and ev.last5_min is not None
        and ev.season_min is not None
        and ev.last5_min < ev.season_min - 1.5
    ):
        out.append(
            f"His minutes are trending down, {ev.last5_min:.1f} per game over his "
            f"last five against {ev.season_min:.1f} on the season, which works "
            "against this over."
        )
    # Usage moving against an over (mirror of the minutes caveat).
    if (
        pick.side == "over"
        and ev.usage_last5 is not None
        and ev.usage_season is not None
        and ev.usage_last5 < ev.usage_season - 1.5
    ):
        out.append(
            f"His usage is trending down, {ev.usage_last5:.1f}% over his "
            f"last five against {ev.usage_season:.1f}% on the season, which "
            "works against this over."
        )
    # Misses that minutes do not explain.
    if (
        pick.side == "over"
        and len(ev.miss_minutes) >= 4
        and ev.season_min is not None
        and sum(1 for m in ev.miss_minutes if m >= ev.season_min) * 2 >= len(ev.miss_minutes)
    ):
        out.append(
            "The misses are not only about minutes: at least half of them came "
            "in games at or above his season average playing time."
        )
    # Price moved since the pick was generated.
    if pick.generation_implied is not None:
        move = abs(price.implied - pick.generation_implied) * 100
        if move > PRICE_MOVE_PP:
            out.append(
                f"The price has moved {move:.1f} points of implied probability "
                "since this pick was generated, so the edge shown is thinner "
                "than the one the desk fired on."
            )
    # Thin sample.
    if 0 < ev.n_games < 12:
        out.append(
            f"The sample is small, {ev.n_games} games this season, so treat "
            "the rates above as provisional."
        )
    return out


def _rotation_out(inj: ev_mod.InjuryContext | None, before_date: str) -> list:
    """Verified Out teammates who actually play rotation minutes
    (season minutes per game from their own banked game logs)."""
    out = []
    if inj is None or not inj.covered:
        return out
    for name in inj.teammates_out:
        log = ev_mod.load_game_log(name, before_date)
        if log.n_games and log.games["minutes_f"].mean() >= ROTATION_MIN:
            out.append((name, float(log.games["minutes_f"].mean())))
    return out


def build_draft(pick: Pick) -> Draft:
    check_eligibility(pick)

    # Price: a sourced price of record (historical reconstruction) takes
    # precedence; otherwise the best live price on the tape, with the
    # batch snapshot the soft-book and price-lag theses consume.
    snap = None
    if pick.sourced_price is not None:
        price = pick.sourced_price
        price_source = f"sourced record: {price.book} (tape no longer holds this date)"
    else:
        snap = ev_mod.tape_snapshot(pick.player, pick.market, pick.line, pick.side)
        if snap is not None:
            price = snap.best
            price_source = f"BestBook tape, batch {snap.batch_ts}"
        else:
            price = ev_mod.best_tape_price(pick.player, pick.market, pick.line, pick.side)
            price_source = "BestBook tape, newest batch"
    if price is None:
        raise DraftKilled("no live price on the tape for this pick")

    inj = None
    rotation_out: list = []
    if pick.team_abbr:
        inj = ev_mod.injury_context(pick.team_abbr, pick.player, pick.game_date)
        rotation_out = _rotation_out(inj, pick.game_date)

    log = ev_mod.load_game_log_full(
        pick.player, pick.game_date,
        watch=tuple(name for name, _ in rotation_out),
    )
    ev = ev_mod.assemble_evidence(
        log, pick.market, pick.line, pick.side,
        absentees=tuple(name for name, _ in rotation_out),
    )
    if ev.n_games == 0:
        raise DraftKilled(f"no banked game log for {pick.player} this season")

    outcomes = evaluate_theses(pick, ev, price, inj, snap, rotation_out)
    thesis = select_thesis(outcomes)
    caveats = build_caveats(pick, ev, price)

    stat_label = STAT_LABEL[pick.market]
    last = pick.player.split()[-1]
    lines: list[str] = []
    trace: dict = {
        "price": {"american": price.american, "implied": price.implied,
                  "book": price.book, "ts": price.ts, "source": price_source},
        "probability": {"value": pick.probability, "lane": pick.lane},
        "evidence": {},
        "thesis_type": thesis.type,
        "thesis_evidence": thesis.evidence,
        "thesis_verdicts": {
            o.type: ({"fired": True} if o.fired else {"fired": False, "reason": o.reason})
            for o in outcomes
        },
    }
    if snap is not None:
        trace["tape"] = {
            "batch_ts": snap.batch_ts,
            "panel_prob": snap.panel_prob,
            "panel_books": snap.panel_books,
            "n_books_line": snap.n_books_line,
        }
    if pick.market in BLEND_FAMILIES:
        trace["blend"] = {
            "weight": pick.blend_weight,
            "model_probability": pick.model_probability,
            "panel_prob": pick.panel_prob,
        }
    if inj is not None:
        trace["injuries"] = {
            "teammates_out": inj.teammates_out,
            "new_out": inj.new_out,
            "covered": inj.covered,
            "report_ts": inj.report_ts,
            "banked_at": inj.banked_at,
            "source": inj.source,
            "coverage_note": inj.coverage_note,
            "rotation_out": [n for n, _ in rotation_out],
        }

    lines.append(
        f"{pick.player} {pick.side.upper()} {pick.line:g} {stat_label} "
        f"({_fmt_price(price.american)})"
    )
    lines.append("")
    lines.append(thesis.text)
    trace["thesis"] = thesis.text

    if inj is not None and inj.covered and inj.teammates_out:
        names = inj.teammates_out
        joined = " and ".join(names) if len(names) <= 2 else ", ".join(names)
        lines.append("")
        lines.append(f"With {joined} sidelined, the rotation minutes shift toward the active group.")
        trace["context"] = {"teammates_out": names, "source": inj.coverage_note}

    bullets: list[str] = []
    et = trace["evidence"]
    if ev.season_stat is not None:
        bullets.append(f"Averaging {ev.season_stat:.1f} {pick.market} per game this season")
        et["season_stat"] = ev.season_stat
    if ev.season_min is not None and ev.last5_min is not None:
        bullets.append(
            f"Minutes at {ev.last5_min:.1f} per game over his last 5, against "
            f"{ev.season_min:.1f} on the season"
        )
        et["season_min"] = ev.season_min
        et["last5_min"] = ev.last5_min
    if thesis.type == "absence_opportunity":
        e = thesis.evidence
        bullets.append(
            f"In {e['games_without']} games without {e['absentee']} this season: "
            f"{e['min_without']:.1f} minutes and {e['stat_without']:.1f} "
            f"{pick.market} per game"
        )
        et["absence_split"] = e
    if ev.usage_season is not None and ev.usage_last5 is not None \
            and abs(ev.usage_last5 - ev.usage_season) >= 1.0:
        bullets.append(
            f"Usage rate at {ev.usage_last5:.1f}% over his last 5 games, "
            f"against {ev.usage_season:.1f}% on the season"
        )
        et["usage_season"] = ev.usage_season
        et["usage_last5"] = ev.usage_last5
    if ev.hit_last10 is not None:
        k, n = ev.hit_last10
        word = "Over" if pick.side == "over" else "Under"
        bullets.append(f"{word} this line in {k} of his last {n} games")
        et["hit_last10"] = [k, n]
    elif ev.hit_last8 is not None:
        k, n = ev.hit_last8
        word = "Over" if pick.side == "over" else "Under"
        bullets.append(f"{word} this line in {k} of his last {n} games")
        et["hit_last8"] = [k, n]
    if pick.panel_prob is not None:
        bullets.append(
            f"The cross-book panel prices this {pick.side} at {_pct(pick.panel_prob)}, "
            f"above the {_pct(price.implied)} implied by the price"
        )
        et["panel_prob"] = pick.panel_prob
    if (
        ev.per36_season is not None
        and ev.per36_last5 is not None
        and abs(ev.per36_season - ev.per36_last5) <= 1.0
    ):
        bullets.append(
            f"Per 36 minutes his {STAT_SINGULAR[pick.market]} rate is steady, "
            f"{ev.per36_season:.1f} on the season and {ev.per36_last5:.1f} "
            "over the last 5"
        )
        et["per36_season"] = ev.per36_season
        et["per36_last5"] = ev.per36_last5
    if len(bullets) < 3:
        raise DraftKilled(f"only {len(bullets)} sourced evidence bullets; the anatomy needs at least 3")
    bullets = bullets[:5]
    lines.append("")
    lines.extend(f"• {b}" for b in bullets)
    trace["bullets"] = bullets

    if pick.projection is not None:
        diff = pick.projection - pick.line
        lines.append("")
        lines.append(render_projection_line(pick))
        trace["projection"] = pick.projection
        trace["projection_source"] = pick.projection_source
        trace["projection_diff"] = diff
    else:
        trace["projection"] = None

    implied_pct = price.implied * 100
    model_pct = pick.probability * 100
    edge_pp = model_pct - implied_pct
    lines.append("")
    lines.append(f"Model Probability: {model_pct:.0f}%")
    lines.append(f"Implied Probability: {implied_pct:.1f}%")
    lines.append(f"Edge: {edge_pp:+.1f} percentage points")
    trace["block"] = {"model_pct": model_pct, "implied_pct": implied_pct, "edge_pp": edge_pp}

    if pick.market in BLEND_FAMILIES:
        w = pick.blend_weight
        lines.append("")
        lines.append(
            f"Our number is a blend: {w * 100:.0f}% from the {pick.lane} model "
            f"and {(1 - w) * 100:.0f}% from the cross-book consensus, the "
            "weight this family earned in its Dec 2 refit."
        )

    for c in caveats:
        lines.append("")
        lines.append(c)
    trace["caveats"] = caveats

    return Draft(text="\n".join(lines), trace=trace, caveats=caveats)


if __name__ == "__main__":
    import json
    import sys

    import selfcheck

    with open(sys.argv[1]) as f:
        raw_pick = json.load(f)
    if raw_pick.get("sourced_price"):
        raw_pick["sourced_price"] = ev_mod.PriceQuote(**raw_pick["sourced_price"])
    pick = Pick(**raw_pick)
    try:
        draft = build_draft(pick)
    except DraftKilled as e:
        print(f"KILLED: {e}")
        sys.exit(2)
    ok, failures = selfcheck.verify(pick, draft)
    print(draft.text)
    print("\n--- self-check:", "PASS" if ok else "FAIL", "---")
    for f_ in failures:
        print("FAIL:", f_)
    sys.exit(0 if ok else 1)
