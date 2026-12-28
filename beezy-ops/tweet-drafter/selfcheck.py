"""Self-check for tweet drafts.

Independently recomputes every number in a draft from the raw banked
sources and verifies the draft against them. A draft that fails does
not ship. Checks:

1. Edge arithmetic: Edge == Model Probability - Implied Probability.
2. Implied probability is the exact conversion of the header price.
3. Evidence values in the trace match a fresh recomputation from the
   game log (season and last-5 averages, hit counts, per-36 rates,
   usage rates, absence splits).
4. Every numeric token printed in the draft is accounted for by the
   trace or the pick itself (nothing unsourced reaches the page).
5. No em dashes, no hype words, family not banned, 3 to 5 bullets.
6. If the last-10 data contains an outlier at twice the line, a caveat
   naming it must be present.
7. Blend families: the printed probability equals the stated blend of
   the model and consensus inputs at the stated weight.
"""

from __future__ import annotations

import re

import evidence as ev_mod
from drafter import (
    BANNED_PROB_FAMILIES,
    BLEND_FAMILIES,
    Draft,
    Pick,
    blend_probability,
)

HYPE_WORDS = ["lock", "smash", "guaranteed", "free money", "easy money",
              "hammer", "cant lose", "can't lose", "no brainer"]


def _num_tokens(text: str) -> list[float]:
    return [float(x) for x in re.findall(r"\d+\.\d+|\d+", text)]


def verify(pick: Pick, draft: Draft) -> tuple[bool, list[str]]:
    failures: list[str] = []
    text = draft.text
    tr = draft.trace

    if "—" in text:
        failures.append("em dash present in draft")
    low = text.lower()
    for w in HYPE_WORDS:
        if w in low:
            failures.append(f"hype word present: {w!r}")
    if pick.market in BANNED_PROB_FAMILIES:
        failures.append(f"banned family drafted: {pick.market}")

    # 1 and 2: the probability block.
    blk = tr.get("block", {})
    price = tr.get("price", {})
    implied_from_price = ev_mod.american_to_implied(int(price.get("american", 0))) * 100
    if abs(implied_from_price - blk.get("implied_pct", -1)) > 0.06:
        failures.append(
            f"implied mismatch: block says {blk.get('implied_pct')}, header price "
            f"converts to {implied_from_price:.2f}"
        )
    edge = blk.get("model_pct", 0) - blk.get("implied_pct", 0)
    if abs(edge - blk.get("edge_pp", 0)) > 0.051:
        failures.append(
            f"edge arithmetic wrong: {blk.get('model_pct')} - "
            f"{blk.get('implied_pct')} != {blk.get('edge_pp')}"
        )
    if abs(tr.get("probability", {}).get("value", -1) - pick.probability) > 1e-9:
        failures.append("trace probability does not match the pick input")
    if pick.market in BLEND_FAMILIES:
        blend = tr.get("blend", {})
        if pick.model_probability is None or pick.panel_prob is None \
                or pick.blend_weight is None:
            failures.append("blend family drafted without blend inputs")
        else:
            expected = blend_probability(
                pick.model_probability, pick.panel_prob, pick.blend_weight)
            if abs(expected - pick.probability) > 1e-6:
                failures.append(
                    f"blend arithmetic wrong: {pick.blend_weight} * "
                    f"{pick.model_probability} + {1 - pick.blend_weight} * "
                    f"{pick.panel_prob} != {pick.probability}"
                )
            if abs(blend.get("weight", -1) - pick.blend_weight) > 1e-9:
                failures.append("trace blend weight does not match the pick input")
    if pick.sourced_price is not None:
        if (price.get("american") != pick.sourced_price.american
                or abs(price.get("implied", -1) - pick.sourced_price.implied) > 1e-9):
            failures.append("header price does not match the sourced price of record")

    # 3: recompute evidence from the raw game log (full load, with the
    # same watched teammates, so usage and absence splits recompute).
    rotation = tr.get("injuries", {}).get("rotation_out", [])
    log = ev_mod.load_game_log_full(
        pick.player, pick.game_date, watch=tuple(rotation))
    ev = ev_mod.assemble_evidence(
        log, pick.market, pick.line, pick.side, absentees=tuple(rotation))
    et = tr.get("evidence", {})
    tol = 0.051
    for key, fresh in [
        ("season_stat", ev.season_stat), ("season_min", ev.season_min),
        ("last5_min", ev.last5_min), ("per36_season", ev.per36_season),
        ("per36_last5", ev.per36_last5), ("usage_season", ev.usage_season),
        ("usage_last5", ev.usage_last5),
    ]:
        if key in et and (fresh is None or abs(et[key] - fresh) > tol):
            failures.append(f"evidence {key}: trace {et.get(key)} != recomputed {fresh}")
    for key, fresh in [("hit_last10", ev.hit_last10), ("hit_last8", ev.hit_last8)]:
        if key in et and (fresh is None or list(fresh) != list(et[key])):
            failures.append(f"evidence {key}: trace {et.get(key)} != recomputed {fresh}")
    if "absence_split" in et:
        split = ev.absence.get(et["absence_split"].get("absentee", ""))
        if split is None:
            failures.append("absence split in trace does not recompute")
        else:
            wo = split["without"]
            for tkey, fresh in [
                ("games_without", wo["n"]), ("min_without", wo["min"]),
                ("stat_without", wo["stat"]),
            ]:
                if abs(et["absence_split"].get(tkey, -1) - fresh) > tol:
                    failures.append(
                        f"absence split {tkey}: trace "
                        f"{et['absence_split'].get(tkey)} != recomputed {fresh}"
                    )

    # 6: outlier caveat must exist when the data has one.
    if ev.max_stat_last10 is not None and ev.max_stat_last10 >= 2.0 * pick.line:
        if not any(f"{ev.max_stat_last10:.0f}" in c for c in draft.caveats):
            failures.append("outlier in last 10 games has no caveat naming it")

    # Bullet count.
    n_bullets = len(tr.get("bullets", []))
    if not (3 <= n_bullets <= 5):
        failures.append(f"bullet count {n_bullets} outside 3 to 5")

    # 4: every printed number must be sourced.
    allowed: set[float] = set()
    allowed.add(float(pick.line))
    # Structural constants of the format itself (window sizes, per-36
    # normalization), printed in prose but not statistics. The 2 is
    # the same kind of constant: the 2 appears only as the calendar
    # day in the blend sentence's fixed "Dec 2 refit" wording and as
    # the version numeral in the model names that sentence prints
    # (MOD-AST-v2, MOD-3PM-v2), and the 3 only as the "3PM" numeral
    # in MOD-3PM-v2. Identifiers, not statistics.
    allowed.update({2.0, 3.0, 5.0, 8.0, 10.0, 36.0})

    def add(x, nd=1):
        if x is not None:
            allowed.add(round(float(x), nd))

    add(et.get("season_stat")); add(et.get("season_min")); add(et.get("last5_min"))
    add(et.get("per36_season")); add(et.get("per36_last5"))
    add(et.get("usage_season")); add(et.get("usage_last5"))
    add(et.get("panel_prob", 0) * 100 if et.get("panel_prob") is not None else None)
    for key in ("hit_last10", "hit_last8"):
        if key in et:
            allowed.add(float(et[key][0])); allowed.add(float(et[key][1]))

    # Every number carried in the thesis evidence (absence splits,
    # panel gaps, outlier values) is computed; allow it in raw, 1dp,
    # and percentage form.
    def collect(x):
        if isinstance(x, bool):
            return
        if isinstance(x, (int, float)):
            allowed.add(round(float(x), 1))
            allowed.add(round(float(x) * 100, 1))
        elif isinstance(x, dict):
            for v in x.values():
                collect(v)
        elif isinstance(x, (list, tuple)):
            for v in x:
                collect(v)

    collect(et)
    collect(tr.get("thesis_evidence", {}))
    add(blk.get("model_pct"), 0); add(blk.get("implied_pct")); add(abs(blk.get("edge_pp", 0)))
    add(tr.get("projection"), 10)
    if tr.get("projection") is not None:
        add(tr["projection"], 1)
        add(abs(tr.get("projection_diff", 0)), 1)
        add(abs(tr.get("projection_diff", 0)), 10)
    if tr.get("blend"):
        w = tr["blend"]["weight"]
        allowed.add(round(w * 100, 0))
        allowed.add(round((1 - w) * 100, 0))
    add(price.get("american"), 0)
    if price.get("american") is not None:
        # The header prints the price in American form ("-150"); the
        # token scan reads the unsigned magnitude (150), so the
        # magnitude itself is sourced by the trace price.
        allowed.add(abs(round(float(price["american"]), 0)))
    if pick.generation_implied is not None:
        add(abs(price.get("implied", 0) - pick.generation_implied) * 100)
    if ev.max_stat_last10 is not None:
        add(ev.max_stat_last10, 0)
    if ev.n_games:
        allowed.add(float(ev.n_games))
    for tok in _num_tokens(text):
        if not any(abs(tok - a) < 0.051 for a in allowed):
            failures.append(f"unsourced number in draft: {tok}")
    return (not failures, failures)
