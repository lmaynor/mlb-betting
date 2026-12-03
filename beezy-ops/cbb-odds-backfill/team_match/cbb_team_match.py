# -*- coding: utf-8 -*-
"""
cbb_team_match.py — CBB team-name matching layer (standalone).

Derived from the Torvik-vs-book screener Luc pasted into the beezy chat on
Dec 2, 2026 (verbatim reference copy:
~/workspace/user/handed-code/torvik_screener_pasted_2026-12-02.py).
ONLY the team-matching layer was adapted: the alias dict, mascot set,
network-tail stripper, name cleaning, base-school keying, and the swap-safe
pair matcher. The screener's pick filters (Torvik-vs-book disagreement
thresholds) were deliberately NOT adopted — MOD-CBB-GL-v1 already beat the
static Torvik prior head-to-head, and disagreement is a witness in beezy
doctrine, never a trigger. No Torvik HTML parsing and no Odds API code here:
plain functions over name strings.

Alias content is the source's, intact. Any beezy-side additions belong in
ALIAS_ADDITIONS (kept separate so the provenance of every entry is clear).

Usage:
    from cbb_team_match import school_key, match_teams, match_pairs

    key = school_key("Texas A&M Aggies")          # -> "texas am"
    res = match_teams(source_names, torvik_names) # naive vs assisted report
    pairs = match_pairs(left_games, right_games)  # (away, home) swap-safe
"""

import re
from typing import Dict, List, Optional, Sequence, Tuple

from rapidfuzz import fuzz

# Fuzzy fallback floor, carried over from the source screener.
MATCH_MIN_SCORE = 78

NETWORK_TAIL_PATTERN = re.compile(
    r"""
    \b(
        # Major networks / streams
        espn\+|espn2|espn|espnu|espnews|
        cbssn|cbs|fox|fs1|fs2|btn|accn|secn|
        acc\ network|sec\ network|big\ ten\ network|pac\-?12|p12|
        peacock|tru(tv)?|tbs|tnt|
        flosports|flo\s?sports|
        msgsn|msg|msg2|sny|
        # Conf/league networks
        mwn|mw\ network|
        summit\ league\ network|
        # Altitude / Midco
        midco(\s*sports(\s*net)?)?|
        altitude(\s*2)?(\s*sports)?|
        # Tournament TV shorthands that show up in Torvik matchup cells
        horz\-?t|nec\-?t|pat\-?t|a10\-?t|caa\-?t|mvc\-?t|soc\-?t|wcc\-?t|
        # "NEC Front Row" and similar
        nec\ front\ row|
        # CW variants
        the\ cw\ network|cw\ network|the\ cw|cw|
        abc|nbc
    )\b.*$
    """,
    re.IGNORECASE | re.VERBOSE
)

MASCOT_TOKENS = {
    "hawks","eagles","tigers","lions","bears","wildcats","bulldogs","panthers","cougars","wolves","wolfpack",
    "rams","raiders","rebels","pirates","knights","spartans","wolverines","cardinals","falcons","bison","hornets",
    "crusaders","minutemen","zips","chippewas","bobcats","broncos","aztecs","aggies","terriers","gaels","jaspers",
    "peacocks","mountaineers","jaguars","vaqueros","deacons","hoyas","bearcats","musketeers","devils","redhawks",
    "billikens","cavaliers","hokies","heels","gophers","rockets","vikings","sycamores","beacons","mastodons",
    "islanders","rattlers","privateers","lumberjacks","cowboys","colonels","demons","braves","bengals","explorers",
    "spiders","owls","phoenix","tribe","trojans","huskies", "sun", "devils",
    "tarheels","yellowjackets","sundevils","hornedfrogs","redwolves","warhawks",
    "bulls","shockers","hurricanes","salukis","quakers","razorbacks", "seminoles", "billikens",
    "penguins","norse","aces","bluejays","mavericks","gauchos","matadors","titans","highlanders",
}

# Source screener's alias dict, content intact (duplicate keys in the source
# collapse identically in a Python dict literal; values unchanged).
ALIAS_EXACT = {
    # A&M family (critical)
    "texas aandm": "texas am",
    "texas a and m": "texas am",
    "texas a m": "texas am",
    "texas am": "texas am",

    # --- George Washington / GW / GWU ---
    "george washington": "george washington",
    "gw": "george washington",
    "gwu": "george washington",
    "george washington u": "george washington",
    "george washington university": "george washington",
    "george washington revolutionaries": "george washington",
    "george washington colonials": "george washington",

    # --- Saint Louis / St Louis / SLU ---
    "saint louis": "saint louis",
    "st louis": "saint louis",
    "st. louis": "saint louis",
    "slu": "saint louis",
    "saint louis billikens": "saint louis",

    # --- Florida State ---
    "florida st": "florida state",
    "florida st.": "florida state",
    "florida state seminoles": "florida state",

    # ---- St. abbreviations (common) ----
    "cleveland st": "cleveland state",
    "wright st": "wright state",
    "chicago st": "chicago state",

    # ---- Saint names ----
    "st bonaventure": "st bonaventure",     # keep canonical key stable
    "st. bonaventure": "st bonaventure",
    "saint bonaventure": "st bonaventure",
    "st bonaventure bonnies": "st bonaventure",

    # ---- Le Moyne ----
    "le moyne": "le moyne",
    "lemoyne": "le moyne",
    "le moyne dolphins": "le moyne",

    # ---- Oakland + Mercyhurst (optional but safe) ----
    "oakland golden grizzlies": "oakland",
    "mercyhurst lakers": "mercyhurst",

    "arizona st.": "arizona state",
    "arizona st": "arizona state",

    "alcorn st.": "alcorn state",
    "alcorn st": "alcorn state",

    # --- Arizona State variants (Odds feed / DK / other books) ---
    "arizona state sun devils": "arizona state",
    "arizona st sun devils": "arizona state",

    # --- Alcorn State variants ---
    "alcorn state braves": "alcorn state",

    # --- Ole Miss / Mississippi variants ---
    "ole miss": "mississippi",
    "mississippi rebels": "mississippi",

    # --- Liberty ---
    "liberty flames": "liberty",
    "liberty": "liberty",

    # --- Winthrop ---
    "winthrop eagles": "winthrop",
    "winthrop": "winthrop",

    # --- Saint Francis ---
    "saint francis pa": "saint francis",
    "st francis pa": "saint francis",
    "st francis (pa)": "saint francis",
    "saint francis (pa)": "saint francis",
    "st francis": "saint francis",
    "saint francis": "saint francis",

    # --- LIU ---
    "liu brooklyn": "liu",
    "liu post": "liu",
    "long island": "liu",
    "long island university": "liu",
    "liu": "liu",

    # --- UMKC / Kansas City ---
    "umkc": "kansas city",
    "missouri kansas city": "kansas city",
    "missouri-kansas city": "kansas city",
    "kc": "kansas city",
    "kansas city roos": "kansas city",
    "kansas city": "kansas city",

    # --- North Dakota ---
    "north dakota": "north dakota",
    "north dakota fighting hawks": "north dakota",

    # --- UC Riverside ---
    "uc riverside": "uc riverside",
    "ucr": "uc riverside",

    # --- Cal State Bakersfield ---
    "cal st bakersfield": "cal state bakersfield",
    "csu bakersfield": "cal state bakersfield",
    "cal state bakersfield": "cal state bakersfield",

    # Nicknames / common alternates
    "mizzou": "missouri",
    "missouri tigers": "missouri",

    # Charleston
    "college of charleston": "charleston",
    "charleston cougars": "charleston",

    # North Carolina A&T
    "north carolina a and t": "north carolina at",
    "north carolina a t": "north carolina at",
    "nc a and t": "north carolina at",
    "nc at": "north carolina at",
    "north carolina at": "north carolina at",
    "north carolina a&t": "north carolina at",

    # IU Indy / IUPUI
    "iupui": "iu indy",
    "iu indianapolis": "iu indy",
    "indiana university indianapolis": "iu indy",
    "iu indy": "iu indy",

    # Wright State
    "wright state raiders": "wright state",

    # UT Martin / Little Rock
    "tennessee martin": "ut martin",
    "ut martin": "ut martin",
    "arkansas little rock": "little rock",
    "ualr": "little rock",
    "little rock trojans": "little rock",

    # Prairie View / Mississippi Valley State
    "prairie view a and m": "prairie view am",
    "prairie view a&m": "prairie view am",
    "prairie view": "prairie view am",
    "mississippi valley st": "mississippi valley state",
    "mvsu": "mississippi valley state",
    "mississippi valley": "mississippi valley state",

    # Cal State campuses
    "cal st northridge": "cal state northridge",
    "csun": "cal state northridge",
    "cal st fullerton": "cal state fullerton",
    "csuf": "cal state fullerton",

    # UC campuses
    "uc santa barbara": "uc santa barbara",
    "ucsb": "uc santa barbara",
    "uc davis": "uc davis",
    "cal davis": "uc davis",
}

# Beezy-side additions, kept separate from the source dict on purpose.
# (Populated by the Dec 2, 2026 j-ed35 validation; see REPORT.md.)
ALIAS_ADDITIONS: Dict[str, str] = {
    # j-ed35 uses the abbreviation; Torvik and the games master spell it out.
    "pfw": "purdue fort wayne",
    # j-ed35 "Pennsylvania Quakers" and the master's "Pennsylvania" are Penn;
    # Torvik's name is already "Penn". (Penn State keys stay "penn state".)
    "pennsylvania": "penn",
    # Same school, renamed in 2022; j-ed35 still carries the old name.
    "dixie state": "utah tech",
    # j-ed35 spells the state out; the canonical key is the source alias's.
    "st francis pennsylvania": "saint francis",
    # Books/j-ed35 shorten Detroit Mercy to Detroit; Torvik/master keep Mercy.
    "detroit": "detroit mercy",
    # Torvik and the master both use "UT Rio Grande Valley".
    "utrgv": "ut rio grande valley",
    # Torvik spells it "Illinois Chicago"; the master uses "UIC". The alias
    # applies symmetrically through school_key, so both references resolve.
    "uic": "illinois chicago",
    # Torvik's "Saint Mary's" cleans to "saint marys"; j-ed35's "St. Mary's"
    # cleans to "st marys". (Mount St. Mary's keys separately and is safe.)
    "st marys": "saint marys",
    # --- Round 2 (from the first validation pass; all are renames or
    # reference-side shortenings, applied symmetrically through school_key)
    # School renamed in 2022; j-ed35 still uses the old name. Both
    # references use "Houston Christian".
    "houston baptist": "houston christian",
    # Both references use the SIU short form.
    "southern illinois edwardsville": "siu edwardsville",
    # School renamed in 2024; both references use "East Texas A&M" in the
    # 2025 and 2026 files (Torvik's S-1 file naming makes this consistent).
    "texas am commerce": "east texas am",
    # The school rebranded to plain "Louisiana"; both references use it.
    # ("louisiana monroe" is a different key and a different school.)
    "louisiana lafayette": "louisiana",
    # Torvik uses "Nebraska Omaha", the master uses "Omaha"; the alias keys
    # both references and j-ed35 to the same string.
    "nebraska omaha": "omaha",
    # Torvik and (in these seasons) the master use "Massachusetts"; the
    # master also carries "UMass" in other seasons, which keys here too.
    "umass": "massachusetts",
    # Torvik uses "USC Upstate", the master "South Carolina Upstate".
    "usc upstate": "south carolina upstate",
    # The master uses "UAlbany" in the 2025/2026 seasons.
    "albany": "ualbany",
    # The master uses "App State" in the 2025/2026 seasons.
    "appalachian state": "app state",
    # The master spells it "California Baptist"; Torvik uses "Cal Baptist",
    # which keys through this alias to the same string.
    "cal baptist": "california baptist",
    # The master uses "Queens University" (Queens College NY is a different
    # school and keys separately).
    "queens": "queens university",
    # --- Round 3 (residuals from the second validation pass; every entry
    # is a verified same-school rename, abbreviation, or reference-side
    # shortening, and applies symmetrically through school_key)
    "central florida": "ucf",                    # both references use UCF
    "florida international": "fiu",              # both references use FIU
    "wisconsin green bay": "green bay",          # both references drop the UW prefix
    "wisconsin milwaukee": "milwaukee",          # both references drop the UW prefix
    "st thomas mn": "st thomas",                 # references drop the (MN) tag
    "georgetown university": "georgetown",       # references drop "University"
    "stonehill college": "stonehill",            # references drop "College"
    "grambling state": "grambling",              # master shortens; Torvik keys via "Grambling St."
    "mcneese state": "mcneese",                  # master shortens; Torvik via "McNeese St."
    "nicholls state": "nicholls",                # master shortens; Torvik via "Nicholls St."
    "louisiana monroe": "ul monroe",             # master uses "UL Monroe"; Torvik symmetric
    "southeastern louisiana": "se louisiana",    # master uses "SE Louisiana"
    "american": "american university",           # master uses the full name; Torvik symmetric
    "connecticut": "uconn",                      # master uses "UConn"; Torvik symmetric
    "loyola maryland": "loyola md",              # Torvik uses "Loyola MD"; master symmetric
}

# --- Beezy adaptation: mascot inventory completion -----------------------
# The source's MASCOT_TOKENS covers only the mascots its author happened to
# hit, and it has no multi-token mascots at all ("Crimson Tide", "Golden
# Eagles", "Fighting Illini"). That was fine for the screener, where BOTH
# sides carried mascots and keyed equally dirty. Our references (Torvik
# CSVs, the games master) are mascot-free, so an unstripped mascot fragment
# breaks the key and shoves the name into the fuzzy step, where
# token_set_ratio then subset-matches it to the WRONG school (measured:
# Arkansas State -> Arkansas, Penn State -> Penn, St. Mary's -> Mount
# St. Mary's). These additions complete the inventory from the actual D1
# mascot list observed in the j-ed35 files. Source set above is untouched.
MASCOT_TOKENS_ADDITIONS = {
    "49ers", "antelopes", "badgers", "beach", "bearkats", "beavers", "bisons",
    "blazers", "bluejays", "boilermakers", "broncs", "bruins", "buckeyes",
    "buffaloes", "cardinal",
    "catamounts", "chanticleers", "colonials", "commodores", "cornhuskers",
    "coyotes", "crimson", "cyclones", "delta", "dolphins", "dons", "dragons",
    "ducks", "dukes",
    "fightin", "fighting", "flames", "flash", "flyers", "friars", "gamecocks",
    "gators", "governors", "greyhounds", "grizzlies", "hatters", "hawkeyes",
    "hens", "herd",
    "hilltoppers",
    "hoosiers", "jackets", "jackrabbits", "jayhawks", "keydets", "knights",
    "lancers", "longhorns", "mustangs", "orange", "royals", "vandals",
    "leathernecks", "leopards", "midshipmen", "miners", "mocs", "monarchs",
    "mountain", "nittany", "anteaters", "ospreys", "paladins", "pilots",
    "pioneers", "pride", "racers", "redbirds", "retrievers", "roadrunners",
    "roos", "runnin",
    "saints", "screaming", "seahawks", "seawolves", "sharks", "skyhawks",
    "sooners", "stags", "tar", "terrapins", "texans", "thunderbirds",
    "tommies", "toreros",
    "trailblazers", "tritons", "utes", "volunteers", "warriors", "waves",
}

MASCOT_PHRASES_ADDITIONS = {
    "big green", "big red", "black bears", "black knights", "blue demons",
    "blue devils",
    "blue hens", "blue hose", "blue raiders", "crimson tide", "delta devils",
    "great danes", "horned frogs", "purple eagles",
    "fightin blue hens", "fighting camels", "fighting hawks", "fighting illini",
    "fighting irish", "golden bears", "golden eagles", "golden flashes",
    "golden gophers", "golden griffins", "golden hurricane", "golden lions",
    "green wave", "mean green", "mountain hawks", "nittany lions",
    "ragin cajuns", "rainbow warriors", "red flash", "red foxes", "red raiders",
    "red storm", "red wolves", "river hawks", "scarlet knights", "tar heels",
    "thundering herd", "wolf pack",
}

_MASCOT_TOKENS_ALL = MASCOT_TOKENS | MASCOT_TOKENS_ADDITIONS


def _apply_aliases(s: str) -> str:
    if s in ALIAS_ADDITIONS:
        return ALIAS_ADDITIONS[s]
    return ALIAS_EXACT.get(s, s)


def strip_rank_prefix(name: str) -> str:
    s = (name or "").strip()
    return re.sub(r"^\s*#?\s*\d+\s+", "", s).strip()


def clean_team(raw: str) -> str:
    """Source screener's name cleaning, unchanged."""
    s = (raw or "").strip()
    s = strip_rank_prefix(s)

    s = NETWORK_TAIL_PATTERN.sub("", s).strip()

    s = s.replace("&", " and ").replace("-", " ").replace("’", "'").replace("‘", "'")
    s = s.lower()

    s = re.sub(r"\buniv(ersity)?\b", "university", s)

    s = re.sub(r"\ba\s*&\s*m\b", "am", s)
    s = re.sub(r"\ba\s+and\s+m\b", "am", s)
    s = re.sub(r"\ba\s*&\s*t\b", "at", s)
    s = re.sub(r"\ba\s+and\s+t\b", "at", s)

    s = re.sub(r"[^\w\s]", "", s)
    s = re.sub(r"\s+", " ", s).strip()

    s = re.sub(r"\bst\b$", "state", s)

    s = re.sub(r"^\s*unc\s+", "north carolina ", s)
    s = re.sub(r"^\s*cal\s+st\s+", "cal state ", s)

    s = re.sub(r"^arizona st\b", "arizona state", s)
    s = re.sub(r"^alcorn st\b", "alcorn state", s)

    s = _apply_aliases(s)
    return s


def base_school_key(cleaned: str) -> str:
    """Strip trailing mascot tokens only; never strip campus words.

    Beezy adaptation: multi-token mascot phrases are stripped before single
    tokens, and the token inventory is the source set plus
    MASCOT_TOKENS_ADDITIONS (see the note above those sets). The source's
    single-token loop below is otherwise unchanged.
    """
    toks = (cleaned or "").split()
    if not toks:
        return ""

    # apply aliases to the full cleaned string first
    full = _apply_aliases(" ".join(toks).strip())
    toks = full.split()

    # strip multi-token mascot phrases (longest first), then single tokens,
    # repeating until stable; never strip the whole name away
    changed = True
    while changed:
        changed = False
        for n in (3, 2):
            if len(toks) > n and " ".join(toks[-n:]) in MASCOT_PHRASES_ADDITIONS:
                toks = toks[:-n]
                changed = True
                break
        if changed:
            continue
        # only strip if tail is a known mascot token
        while len(toks) >= 2 and toks[-1] in _MASCOT_TOKENS_ALL:
            toks = toks[:-1]
            changed = True

    base = " ".join(toks).strip()
    base = _apply_aliases(base)
    return base


def school_key(raw: str) -> str:
    """One-call canonical key for any raw team name string."""
    return base_school_key(clean_team(raw))


def best_match(key: str, candidates: Sequence[str]) -> Tuple[Optional[str], float]:
    """Source screener's fuzzy scorer: max(ratio, token_set_ratio)."""
    best = None
    best_score = -1.0
    for c in candidates:
        sc = max(fuzz.ratio(key, c), fuzz.token_set_ratio(key, c))
        if sc > best_score:
            best_score = sc
            best = c
    return best, best_score


def _best_by_ratio(key: str, candidates: Sequence[str]) -> Tuple[Optional[str], float]:
    best = None
    best_score = -1.0
    for c in candidates:
        sc = fuzz.ratio(key, c)
        if sc > best_score:
            best_score = sc
            best = c
    return best, best_score


def match_teams(
    source_names: Sequence[str],
    reference_names: Sequence[str],
    min_score: float = MATCH_MIN_SCORE,
) -> Dict:
    """
    Match a list of source team names against a reference name list.

    Reports the naive join (exact raw-string equality) next to the
    matcher-assisted join (school_key equality, then a fuzzy step over
    school keys), so the lift from the matching layer is measurable.

    Fuzzy-step adaptation (beezy, from the Dec 2 validation): candidates
    are RANKED by fuzz.ratio, not by the source's max(ratio, token_set).
    Against a mascot-free reference, token_set_ratio scores 100 for any
    subset key and the source's first-max tie-break then subset-matches
    schools to the wrong program (measured: Arkansas State -> Arkansas,
    Penn State -> Penn, Sam Houston State -> Houston). Acceptance: ratio
    >= min_score, or ratio >= 70 with token_set >= 90 (rescues legitimate
    reference-side shortenings like Grambling State -> Grambling).
    best_match() above keeps the source's scorer for pair matching, where
    both sides carry full names and the pair constraint bounds the risk.

    Returns a dict with counts, per-method breakdown, the matched mapping
    (source raw -> reference raw), and the explicit residual unmatched list.
    """
    ref_raw = list(dict.fromkeys(reference_names))
    ref_set = set(ref_raw)
    ref_by_key: Dict[str, str] = {}
    for r in ref_raw:
        ref_by_key.setdefault(school_key(r), r)
    ref_keys = sorted(ref_by_key)

    out = {
        "n_source": 0,
        "naive_matched": 0,
        "assisted_matched": 0,
        "by_method": {"naive_exact": 0, "key_exact": 0, "fuzzy": 0},
        "mapping": {},
        "unmatched": [],
    }
    for name in dict.fromkeys(source_names):
        out["n_source"] += 1
        if name in ref_set:
            out["naive_matched"] += 1
            out["assisted_matched"] += 1
            out["by_method"]["naive_exact"] += 1
            out["mapping"][name] = name
            continue
        k = school_key(name)
        if k and k in ref_by_key:
            out["assisted_matched"] += 1
            out["by_method"]["key_exact"] += 1
            out["mapping"][name] = ref_by_key[k]
            continue
        if k:
            cand, ratio = _best_by_ratio(k, ref_keys)
            if cand is not None and (
                ratio >= min_score
                or (ratio >= 70 and fuzz.token_set_ratio(k, cand) >= 90)
            ):
                out["assisted_matched"] += 1
                out["by_method"]["fuzzy"] += 1
                out["mapping"][name] = ref_by_key[cand]
                continue
        out["unmatched"].append(name)
    return out


def match_pairs(
    left_pairs: Sequence[Tuple[str, str]],
    right_pairs: Sequence[Tuple[str, str]],
    min_score: float = MATCH_MIN_SCORE,
) -> Dict:
    """
    Swap-safe matcher over (away, home) name-string pairs, adapted from the
    source screener's match_torvik_to_dk: exact ordered pair on base keys,
    then swapped pair, then unordered team-set, then fuzzy ordered, then
    fuzzy swapped. A pair counts as matched only when BOTH teams resolve.

    Returns matched entries {left, right, swapped, method}, plus the
    explicit unmatched left pairs.
    """
    def keyed(pairs):
        return [(school_key(a), school_key(h)) for a, h in pairs]

    right_keyed = keyed(right_pairs)
    by_pair: Dict[Tuple[str, str], int] = {}
    by_pair_swapped: Dict[Tuple[str, str], int] = {}
    by_set: Dict[frozenset, int] = {}
    for i, (a, h) in enumerate(right_keyed):
        by_pair.setdefault((a, h), i)
        by_pair_swapped.setdefault((h, a), i)
        by_set.setdefault(frozenset([a, h]), i)

    right_away_keys = sorted(set(a for a, _ in right_keyed))
    right_home_keys = sorted(set(h for _, h in right_keyed))

    matched = []
    unmatched = []
    for li, (la, lh) in enumerate(keyed(left_pairs)):
        hit = None  # (right_index, swapped, method)
        if (la, lh) in by_pair:
            hit = (by_pair[(la, lh)], False, "exact")
        elif (la, lh) in by_pair_swapped:
            hit = (by_pair_swapped[(la, lh)], True, "swapped")
        elif frozenset([la, lh]) in by_set:
            ri = by_set[frozenset([la, lh])]
            ra, rh = right_keyed[ri]
            hit = (ri, (rh == la and ra == lh), "set")
        else:
            ba, sa = best_match(la, right_away_keys)
            bh, sh = best_match(lh, right_home_keys)
            if ba and bh and sa >= min_score and sh >= min_score and (ba, bh) in by_pair:
                hit = (by_pair[(ba, bh)], False, "fuzzy")
            else:
                ba2, sa2 = best_match(la, right_home_keys)
                bh2, sh2 = best_match(lh, right_away_keys)
                if ba2 and bh2 and sa2 >= min_score and sh2 >= min_score and (ba2, bh2) in by_pair_swapped:
                    hit = (by_pair_swapped[(ba2, bh2)], True, "fuzzy_swapped")
        if hit is None:
            unmatched.append(left_pairs[li])
        else:
            ri, swapped, method = hit
            matched.append({
                "left": left_pairs[li],
                "right": right_pairs[ri],
                "swapped": swapped,
                "method": method,
            })
    return {"matched": matched, "unmatched": unmatched}
