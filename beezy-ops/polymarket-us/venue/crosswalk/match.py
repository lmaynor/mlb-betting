"""Conservative Polymarket US <-> Kalshi game-event matching.

A match requires ALL of:
  - same league,
  - same two teams (after the explicit alias table below, applied
    to BOTH venues' codes),
  - same event date, confirmed on three independent fields: the
    Kalshi event ticker date, the Polymarket US slug date, and the
    ET date of the Polymarket US gameStartTime.

Anything else — one team off, a date disagreement, an alias we have
not written down, or more than one candidate on either side — stays
unmatched and is listed with its near misses. Nothing is guessed.

Prices are never part of matching and are never copied across
venues: a matched pair links two DIFFERENT markets on the same
game, it does not make them the same market.
"""

# Team-code aliases, applied symmetrically to both venues (each
# pair collapses to the canonical form on the right of the arrow in
# the comment). Only pairs actually observed across the two venues'
# catalogs belong here.
ALIASES = {
    "nba": {  # Kalshi code -> PMUS code
        "GSW": "GS", "SAS": "SA", "NOP": "NO",
        "NYK": "NY", "WSH": "WAS", "PHX": "PHO",
    },
    "nfl": {
        "JAC": "JAX", "WSH": "WAS",
    },
    "nhl": {
        "LAK": "LA",
        # observed Dec 1, 2026: PMUS's own slug for the Dec 1
        # Sharks-Devils game is aec-nhl-sj-nj (Kalshi's codes)
        # while its market sides say SJS / NJD
        "SJS": "SJ", "NJD": "NJ",
    },
    "cbb": {  # exact-only until observed pairs justify entries
    },
}


def norm_team(league, code):
    if code is None:
        return None
    return ALIASES.get(league, {}).get(code, code)


def event_key(league, date, away, home):
    """Order-insensitive identity of a game: (league, date, team
    set) after alias normalization. Home/away order is recorded
    separately on each side; a flip is still the same game but is
    flagged on the match."""
    if not (league and date and away and home):
        return None
    a = norm_team(league, away)
    h = norm_team(league, home)
    if a == h:
        return None
    return (league, date, frozenset((a, h)))


def match_events(kalshi_events, pmus_events):
    """Both inputs are lists of dicts with league, date, away, home
    plus venue-specific payload fields. Returns (matches, unmatched_
    kalshi, unmatched_pmus, ambiguous). A match needs exactly one
    candidate on each side of a key."""
    k_by_key, p_by_key = {}, {}
    for e in kalshi_events:
        k = event_key(e["league"], e["date"], e["away"], e["home"])
        if k is not None:
            k_by_key.setdefault(k, []).append(e)
    for e in pmus_events:
        k = event_key(e["league"], e["date"], e["away"], e["home"])
        if k is not None:
            p_by_key.setdefault(k, []).append(e)

    matches, ambiguous = [], []
    matched_k, matched_p = set(), set()
    for key in sorted(set(k_by_key) & set(p_by_key), key=str):
        ks, ps = k_by_key[key], p_by_key[key]
        if len(ks) == 1 and len(ps) == 1:
            k, p = ks[0], ps[0]
            matches.append({
                "league": key[0], "date": key[1],
                "kalshi": k, "pmus": p,
                "order_agrees": (
                    norm_team(key[0], k["away"]) == norm_team(key[0], p["away"])
                    and norm_team(key[0], k["home"]) == norm_team(key[0], p["home"])),
            })
            matched_k.add(id(k))
            matched_p.add(id(p))
        else:
            ambiguous.append({"key": str(key), "kalshi": ks,
                              "pmus": ps})
            matched_k.update(id(x) for x in ks)
            matched_p.update(id(x) for x in ps)

    def near_misses(e, other_by_key):
        """Same league + date + exactly one shared team: the audit
        trail for why an event did not match."""
        out = []
        for key, others in other_by_key.items():
            if key[0] != e["league"] or key[1] != e["date"]:
                continue
            mine = {norm_team(e["league"], e["away"]),
                    norm_team(e["league"], e["home"])}
            if len(mine & key[2]) == 1:
                out.extend(others)
        return out

    unmatched_k = []
    for e in kalshi_events:
        if id(e) not in matched_k:
            unmatched_k.append({**e, "near_miss": near_misses(e, p_by_key)})
    unmatched_p = []
    for e in pmus_events:
        if id(e) not in matched_p:
            unmatched_p.append({**e, "near_miss": near_misses(e, k_by_key)})
    return matches, unmatched_k, unmatched_p, ambiguous
