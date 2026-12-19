"""Contest database operations. Every state change is ONE transaction, and every money movement is a ledger row.

All SQL goes through `text()` with named params (pg8000 requirement, CONTEXT.md 15.2). Row locking (`FOR UPDATE`) is added only on
Postgres. Server time is passed in as `now`; nothing reads a client clock.
"""
from __future__ import annotations

import json
from dataclasses import replace
from datetime import datetime, timezone
from typing import Mapping, Sequence

import sqlalchemy as sa
from sqlalchemy import text

from contest import sgp
from contest.cashout import CashoutOffer, CashoutRefused, cashout_offer
from contest.grading import grade_leg, settle_bet
from contest.names import NameInvalid, validate_display_name
from contest.odds import boosted_payout_cents, payout_cents
from contest.rules import ContestRules
from contest.slips import GameInfo, Leg, Quote, Slip, SlipError, market_line_key, parse_ts, validate_round_robin, validate_slip, win_decimal


class ContestError(Exception):
    def __init__(self, code: str, message: str = ""):
        super().__init__(f"{code}: {message}" if message else code)
        self.code, self.message = code, message


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


def _lock(c, sql: str) -> str:
    return sql if c.dialect.name == "sqlite" else sql + " FOR UPDATE"


def _rules(c, contest_id: int) -> ContestRules:
    row = c.execute(text("SELECT rules_json, status FROM contest WHERE id = :i"), {"i": contest_id}).first()
    if row is None:
        raise ContestError("NO_CONTEST", f"contest {contest_id} does not exist")
    return ContestRules.from_json(row[0])


def _ledger(c, entry_id: int, now: datetime, kind: str, amount_cents: int, bet_id: int | None = None, note: str | None = None) -> int:
    """Move money: update the cached balance and append the ledger row in the same transaction. Returns the new balance."""
    c.execute(text("UPDATE contest_entry SET balance_cents = balance_cents + :a WHERE id = :e"), {"a": amount_cents, "e": entry_id})
    bal = c.execute(text("SELECT balance_cents FROM contest_entry WHERE id = :e"), {"e": entry_id}).scalar_one()
    c.execute(text("""INSERT INTO contest_ledger (entry_id, ts, kind, amount_cents, bet_id, balance_after_cents, note)
                      VALUES (:e, :ts, :k, :a, :b, :bal, :n)"""),
              {"e": entry_id, "ts": iso(now), "k": kind, "a": amount_cents, "b": bet_id, "bal": bal, "n": note})
    return int(bal)


def _consume_boost(c, entry_id: int) -> None:
    """Take one profit boost off the entry, inside the caller's transaction. Raises NO_BOOSTS when none remain; the
    guarded UPDATE is the whole check, so two placements cannot spend the same last boost."""
    n = c.execute(text("UPDATE contest_entry SET boosts_remaining = boosts_remaining - 1 WHERE id = :e AND COALESCE(boosts_remaining, 0) > 0"),
                  {"e": entry_id}).rowcount
    if n != 1:
        raise SlipError("NO_BOOSTS", "no profit boosts left")


def _restore_boost(c, entry_id: int) -> None:
    """Give a boost back (a boosted bet pushed or voided in full). Only ever called from the one settlement transition
    that closes the bet, so it cannot fire twice for the same bet. Cashed-out bets keep the boost consumed."""
    c.execute(text("UPDATE contest_entry SET boosts_remaining = COALESCE(boosts_remaining, 0) + 1 WHERE id = :e"), {"e": entry_id})


# ------------------------------------------------------------------------------------------------------------ setup

def create_contest(engine, slug: str, name: str, rules: ContestRules, now: datetime,
                   starts_at: datetime | None = None, ends_at: datetime | None = None) -> int:
    with engine.begin() as c:
        return c.execute(text("""INSERT INTO contest (slug, name, sport, status, starts_at, ends_at, rules_json, created_at)
                                 VALUES (:s, :n, :sp, 'open', :st, :en, :r, :ca) RETURNING id"""),
                         {"s": slug, "n": name, "sp": rules.sport, "st": iso(starts_at) if starts_at else None,
                          "en": iso(ends_at) if ends_at else None, "r": rules.to_json(), "ca": iso(now)}).scalar_one()


def ensure_contest(engine, slug: str, name: str, sport: str, invite_code: str | None, invite_uses: int, now: datetime) -> dict:
    """Idempotent first-run setup: create the contest (default rules for the sport) and the invite code ONLY if they do not exist. Never
    changes an existing contest or invite, so running it twice, or after players have joined, is safe."""
    if sport not in ("ncaaf", "ncaab"):
        raise ContestError("BAD_SPORT", "sport is ncaaf or ncaab")
    existing = contest_by_slug(engine, slug)
    created = existing is None
    cid = create_contest(engine, slug, name, ContestRules(sport=sport), now) if created else existing["id"]
    invite_created = False
    if invite_code:
        with engine.connect() as c:
            have = c.execute(text("SELECT 1 FROM contest_invite WHERE upper(code) = :k"), {"k": invite_code.strip().upper()}).first() is not None
        if not have:
            create_invite(engine, cid, invite_code, invite_uses, now)
            invite_created = True
    return {"contest_id": cid, "created": created, "invite_created": invite_created}


def create_invite(engine, contest_id: int, code: str, max_uses: int, now: datetime) -> None:
    with engine.begin() as c:
        c.execute(text("INSERT INTO contest_invite (code, contest_id, max_uses, uses, created_at) VALUES (:c, :i, :m, 0, :n)"),
                  {"c": code, "i": contest_id, "m": max_uses, "n": iso(now)})


def invite_valid(engine, contest_id: int, code: str) -> bool:
    """Return True if `code` exists for `contest_id` and still has remaining uses."""
    k = (code or "").strip().upper()
    if not k:
        return False
    with engine.connect() as c:
        row = c.execute(
            text("SELECT 1 FROM contest_invite WHERE upper(code) = :k AND contest_id = :c AND uses < max_uses"),
            {"k": k, "c": contest_id},
        ).first()
        return row is not None


def upsert_game(engine, contest_id: int, espn_event_id: str, commence_time: datetime, away_team: str | None = None,
                home_team: str | None = None, bp_key: str | None = None, round_label: str | None = None) -> int:
    """Insert the game or refresh its schedule fields (never its status or score). Keyed by (contest, ESPN event id)."""
    with engine.begin() as c:
        row = c.execute(text("SELECT id FROM contest_game WHERE contest_id = :c AND espn_event_id = :e"),
                        {"c": contest_id, "e": str(espn_event_id)}).first()
        p = {"c": contest_id, "e": str(espn_event_id), "ct": iso(commence_time), "a": away_team, "h": home_team, "b": bp_key, "r": round_label}
        if row:
            c.execute(text("""UPDATE contest_game SET commence_time = :ct, away_team = COALESCE(:a, away_team),
                              home_team = COALESCE(:h, home_team), bp_key = COALESCE(:b, bp_key),
                              round_label = COALESCE(:r, round_label) WHERE id = :id"""), {**p, "id": row[0]})
            return int(row[0])
        sport = c.execute(text("SELECT sport FROM contest WHERE id = :c"), {"c": contest_id}).scalar_one()
        return c.execute(text("""INSERT INTO contest_game (contest_id, sport, espn_event_id, bp_key, away_team, home_team, commence_time, round_label)
                                 VALUES (:c, :sp, :e, :b, :a, :h, :ct, :r) RETURNING id"""), {**p, "sp": sport}).scalar_one()


def set_game_meta(engine, game_id: int, teams: dict | None = None, state: dict | None = None) -> None:
    """Display data only (team ids / ranks for the logos, the live score line). Never read by betting or grading."""
    with engine.begin() as c:
        c.execute(text("UPDATE contest_game SET teams_json = COALESCE(:t, teams_json), state_json = COALESCE(:s, state_json) WHERE id = :g"),
                  {"t": json.dumps(teams, sort_keys=True) if teams is not None else None,
                   "s": json.dumps(state, sort_keys=True) if state is not None else None, "g": game_id})


def write_quotes(engine, game_id: int, quotes: Mapping[tuple, Quote], fetched_at: datetime, source: str | None = None) -> None:
    """Replace the stored board for one game with `quotes` ({(market, side): Quote}). `fetched_at` is the FEED's own timestamp."""
    with engine.begin() as c:
        for (market, side), q in quotes.items():
            p = {"g": game_id, "m": market, "s": side, "l": q.line, "p": q.price, "t": iso(fetched_at), "src": source}
            # One upsert per quote on the (game_id, market, side) PK (was a SELECT + INSERT/UPDATE pair).
            # ON CONFLICT ... excluded works identically on Postgres and SQLite, and the DO UPDATE sets
            # exactly the four fields the old UPDATE set; every other column is part of the key.
            c.execute(text("""INSERT INTO contest_quote (game_id, market, side, line, price, fetched_at, source)
                              VALUES (:g, :m, :s, :l, :p, :t, :src)
                              ON CONFLICT (game_id, market, side)
                              DO UPDATE SET line = excluded.line, price = excluded.price,
                                            fetched_at = excluded.fetched_at, source = excluded.source"""), p)


def load_board(engine, contest_id: int) -> dict[tuple, Quote]:
    """Every stored quote of the contest as {(game_id, market, side): Quote}, the form validate_slip and cash out take."""
    with engine.connect() as c:
        rows = c.execute(text("""SELECT q.game_id, q.market, q.side, q.line, q.price, q.fetched_at, q.source FROM contest_quote q
                                 JOIN contest_game g ON g.id = q.game_id WHERE g.contest_id = :c"""), {"c": contest_id}).all()
    return {(gid, m, s): Quote(None if ln is None else float(ln), int(px), parse_ts(t), src) for gid, m, s, ln, px, t, src in rows}


def _valid_name(c, contest_id: int, raw: str, exclude_entry: int | None) -> tuple[str, str]:
    """Clean and validate a display name and check nobody else in the contest has its KEY. -> (display, key)."""
    try:
        display, key = validate_display_name(raw)
    except NameInvalid as e:
        raise ContestError(e.code, e.message) from e
    row = c.execute(text("SELECT id FROM contest_entry WHERE contest_id = :c AND name_key = :k"), {"c": contest_id, "k": key}).first()
    if row is not None and (exclude_entry is None or int(row[0]) != exclude_entry):
        raise ContestError("NAME_TAKEN", "that name is taken")
    return display, key


def rename_entry(engine, contest_id: int, user_id: str, new_name: str, now: datetime) -> str:
    """A player changes their own display name (re-casing the same name is free), unique per contest."""
    with engine.begin() as c:
        row = c.execute(text(_lock(c, "SELECT id, name_key, name_changes FROM contest_entry WHERE contest_id = :c AND user_id = :u")),
                        {"c": contest_id, "u": user_id}).first()
        if row is None:
            raise ContestError("NOT_ENTERED", "join the contest first")
        entry_id, old_key = int(row[0]), row[1]
        display, key = _valid_name(c, contest_id, new_name, exclude_entry=entry_id)
        changed = key != old_key
        c.execute(text("UPDATE contest_entry SET display_name = :d, name_key = :k, name_changes = name_changes + :n WHERE id = :e"),
                  {"d": display, "k": key, "n": 1 if changed else 0, "e": entry_id})
        return display


def admin_rename(engine, entry_id: int, new_name: str) -> str:
    """An organiser renames any entry (impersonation, a name that slipped through). No rename limit; still unique and valid."""
    with engine.begin() as c:
        row = c.execute(text("SELECT contest_id FROM contest_entry WHERE id = :e"), {"e": entry_id}).first()
        if row is None:
            raise ContestError("NO_ENTRY", f"entry {entry_id} not found")
        display, key = _valid_name(c, int(row[0]), new_name, exclude_entry=entry_id)
        c.execute(text("UPDATE contest_entry SET display_name = :d, name_key = :k WHERE id = :e"), {"d": display, "k": key, "e": entry_id})
        return display


def join_contest(engine, contest_id: int, user_id: str, display_name: str, invite_code: str, now: datetime) -> int:
    """Join with an invite code and receive the starting bankroll. Idempotent: a user already in gets their entry back and the
    invite is not consumed again."""
    with engine.begin() as c:
        rules = _rules(c, contest_id)
        row = c.execute(text("SELECT id FROM contest_entry WHERE contest_id = :c AND user_id = :u"), {"c": contest_id, "u": user_id}).first()
        if row:
            return int(row[0])
        used = c.execute(text("UPDATE contest_invite SET uses = uses + 1 WHERE upper(code) = :k AND contest_id = :c AND uses < max_uses"),
                         {"k": (invite_code or "").strip().upper(), "c": contest_id}).rowcount
        if used != 1:
            raise ContestError("INVITE_INVALID", "invite code is wrong or used up")
        display, key = _valid_name(c, contest_id, display_name, exclude_entry=None)     # raises (and rolls the invite use back) on a bad or taken name
        try:
            eid = c.execute(text("""INSERT INTO contest_entry (contest_id, user_id, display_name, name_key, balance_cents, status, joined_at, boosts_remaining)
                                    VALUES (:c, :u, :d, :k, 0, 'active', :n, :b) RETURNING id"""),
                            {"c": contest_id, "u": user_id, "d": display, "k": key, "n": iso(now), "b": rules.profit_boosts_per_player}).scalar_one()
        except sa.exc.IntegrityError as exc:                                              # two players claiming one name at the same moment
            raise ContestError("NAME_TAKEN", "someone just took that name") from exc
        _ledger(c, eid, now, "START", rules.start_bankroll_cents, note="starting bankroll")
        return int(eid)


def remove_entry(engine, contest_id: int, entry_id: int, restore_code: str, now: datetime) -> dict:
    """Organiser repair tool for test or disavowed joins. Removes the entry and its ledger rows in one transaction
    (the ledger rows go with the entry because the entry is being un-happened, and the deletion itself is recorded in
    the admin log by the caller). Refuses if the entry has any bets or blackjack hands."""
    with engine.begin() as c:
        row = c.execute(
            text("SELECT id, user_id, display_name FROM contest_entry WHERE contest_id = :c AND id = :e"),
            {"c": contest_id, "e": entry_id},
        ).first()
        if row is None:
            raise ContestError("NO_ENTRY", f"entry {entry_id} not found")
        bets = c.execute(text("SELECT COUNT(*) FROM contest_bet WHERE entry_id = :e"), {"e": entry_id}).scalar_one()
        bj = c.execute(text("SELECT COUNT(*) FROM contest_blackjack WHERE entry_id = :e"), {"e": entry_id}).scalar_one()
        if int(bets) > 0 or int(bj) > 0:
            raise ContestError("HAS_BETS", "entry has bets or blackjack hands and cannot be removed")
        c.execute(text("DELETE FROM contest_ledger WHERE entry_id = :e"), {"e": entry_id})
        c.execute(text("DELETE FROM contest_entry WHERE id = :e"), {"e": entry_id})
        k = (restore_code or "").strip().upper()
        invite_restored = False
        if k:
            rc = c.execute(
                text("UPDATE contest_invite SET uses = CASE WHEN uses > 0 THEN uses - 1 ELSE 0 END WHERE upper(code) = :k AND contest_id = :c"),
                {"k": k, "c": contest_id},
            ).rowcount
            invite_restored = rc == 1
        return {
            "entry_id": int(row[0]),
            "user_id": str(row[1]),
            "display_name": str(row[2]),
            "invite_restored": invite_restored,
        }


# ------------------------------------------------------------------------------------------------------------ placing

def _bet_dict(c, bet_id: int) -> dict:
    b = c.execute(text("""SELECT id, entry_id, kind, stake_cents, payout_cents, status, teaser_points, idempotency_key, phase,
                          group_id, ticket_price, group_model, boost_bp, boosted_payout_cents, placed_at, settled_at FROM contest_bet WHERE id = :i"""), {"i": bet_id}).mappings().one()
    legs = c.execute(text("""SELECT game_id, market, side, line, price, result FROM contest_leg WHERE bet_id = :i ORDER BY id"""),
                     {"i": bet_id}).mappings().all()
    return {**dict(b), "legs": [dict(x) for x in legs]}


def _bet_dicts(c, bet_ids: Sequence[int]) -> list[dict]:
    """`_bet_dict` for many bets in TWO queries total (bets, then every leg grouped in Python), in the order
    `bet_ids` names them. The feed used to pay one bet query plus one leg query per bet (API audit 2026-12-01)."""
    ids = [int(i) for i in bet_ids]
    if not ids:
        return []
    bet_stmt = text("""SELECT id, entry_id, kind, stake_cents, payout_cents, status, teaser_points, idempotency_key, phase,
                          group_id, ticket_price, group_model, boost_bp, boosted_payout_cents, placed_at, settled_at FROM contest_bet WHERE id IN :ids""").bindparams(
        sa.bindparam("ids", expanding=True))
    by_id = {int(b["id"]): {**dict(b), "legs": []} for b in c.execute(bet_stmt, {"ids": ids}).mappings().all()}
    leg_stmt = text("""SELECT bet_id, game_id, market, side, line, price, result FROM contest_leg
                       WHERE bet_id IN :ids ORDER BY bet_id, id""").bindparams(sa.bindparam("ids", expanding=True))
    for leg in c.execute(leg_stmt, {"ids": ids}).mappings().all():
        bet = by_id.get(int(leg["bet_id"]))
        if bet is not None:
            bet["legs"].append({k: leg[k] for k in ("game_id", "market", "side", "line", "price", "result")})
    return [by_id[i] for i in ids if i in by_id]


def _open_entry(c, contest_id: int, user_id: str):
    """Common preamble of every placement: contest open, entry locked (Postgres) and found. -> (rules, entry_id, balance, status)."""
    rules = _rules(c, contest_id)
    if c.execute(text("SELECT status FROM contest WHERE id = :i"), {"i": contest_id}).scalar_one() != "open":
        raise ContestError("CONTEST_CLOSED", "this contest is not open for bets")
    entry = c.execute(text(_lock(c, "SELECT id, balance_cents, status FROM contest_entry WHERE contest_id = :c AND user_id = :u")),
                      {"c": contest_id, "u": user_id}).first()
    if entry is None:
        raise ContestError("NOT_ENTERED", "join the contest first")
    return rules, int(entry[0]), int(entry[1]), entry[2]


def _games_for(c, contest_id: int, legs) -> dict[int, GameInfo]:
    games: dict[int, GameInfo] = {}
    # A parlay names the same game on several legs; look each distinct game up once, not once per leg.
    seen: set[int] = set()
    for leg in legs:
        if leg.game_id in seen:
            continue
        seen.add(leg.game_id)
        g = c.execute(text("SELECT commence_time, status, state_json FROM contest_game WHERE id = :g AND contest_id = :c"),
                      {"g": leg.game_id, "c": contest_id}).first()
        if g:
            ht = c.execute(text("SELECT 1 FROM contest_halftime WHERE game_id = :g AND state = 'open'"), {"g": leg.game_id}).first() is not None
            period, clock_s, is_live = None, None, False
            home_score = away_score = None
            if g[2]:
                try:
                    st = json.loads(g[2])
                except (TypeError, ValueError):
                    st = None
                if isinstance(st, dict) and g[1] == "scheduled" and "home_score" in st:
                    is_live = True
                    period = int(st["period"]) if st.get("period") is not None else None
                    clock_s = float(st["clock_s"]) if st.get("clock_s") is not None else None
                    home_score = int(st["home_score"])
                    away_score = int(st["away_score"])
            games[leg.game_id] = GameInfo(parse_ts(g[0]), g[1], ht, period=period, clock_s=clock_s, is_live=is_live,
                                          home_score=home_score, away_score=away_score)
    return games


def _open_risk(c, entry_id: int) -> int:
    return int(c.execute(text("SELECT COALESCE(SUM(stake_cents), 0) FROM contest_bet WHERE entry_id = :e AND status = 'pending'"),
                         {"e": entry_id}).scalar_one())


def _hedge_check(c, entry_id: int, legs) -> None:
    """Hedge guard, cross-bet half (OPS-110 arbitrage guards): an entry may not HOLD both sides of the same
    (game, market, line) across separate bets. Raises HEDGE_BOTH_SIDES when any of `legs` faces a leg of one of
    the entry's PENDING bets on the opposite side of the same market line. Settled and cashed-out bets are not
    open positions and never block; the within-slip half lives in validate_slip."""
    if not legs:
        return
    rows = c.execute(text("""SELECT l.game_id, l.market, l.side, l.line FROM contest_leg l
                             JOIN contest_bet b ON b.id = l.bet_id
                             WHERE b.entry_id = :e AND b.status = 'pending'"""), {"e": entry_id}).all()
    if not rows:
        return
    held = {}
    for gid, market, side, line in rows:
        held.setdefault(market_line_key(Leg(int(gid), market, side, None if line is None else float(line), -110)), set()).add(side)
    for leg in legs:
        others = held.get(market_line_key(leg), set())
        if any(s != leg.side for s in others):
            raise SlipError("HEDGE_BOTH_SIDES",
                            f"this entry already holds the other side of game {leg.game_id} {leg.market} at that line")


def _boost_figures(slip: Slip, rules: ContestRules) -> tuple[int, int | None]:
    """(boost_bp, quoted boosted all-win return) for a boosted slip; (0, None) when the slip is not boosted."""
    if not slip.boost:
        return 0, None
    base = payout_cents(slip.stake_cents, win_decimal(slip.kind, slip.legs, rules, slip.ticket_price))
    return rules.profit_boost_bp, boosted_payout_cents(base, slip.stake_cents, rules.profit_boost_bp)


def _insert_bet(c, entry_id: int, slip: Slip, now: datetime, phase: str, board, group_id: str | None = None,
                boost_bp: int = 0, boosted_payout_cents: int | None = None) -> int:
    """Write one bet, its legs (with the exact line / price / quote time the bettor got) and the stake debit."""
    bet_id = c.execute(text("""INSERT INTO contest_bet (entry_id, kind, stake_cents, status, teaser_points, idempotency_key, phase, group_id, ticket_price, group_model, boost_bp, boosted_payout_cents, placed_at)
                               VALUES (:e, :k, :s, 'pending', :tp, :ik, :ph, :gr, :tk, :gm, :bb, :bp, :n) RETURNING id"""),
                       {"e": entry_id, "k": slip.kind, "s": slip.stake_cents, "tp": slip.legs[0].teaser_points if slip.kind == "teaser" else 0.0,
                        "ik": slip.idempotency_key, "ph": phase, "gr": group_id, "tk": slip.ticket_price,
                        "gm": json.dumps(slip.group_model) if slip.group_model is not None else None,
                        "bb": boost_bp, "bp": boosted_payout_cents, "n": iso(now)}).scalar_one()
    for leg in slip.legs:
        q = board.get((leg.game_id, leg.market, leg.side)) if board else None
        c.execute(text("""INSERT INTO contest_leg (bet_id, game_id, market, side, line, price, quote_fetched_at)
                          VALUES (:b, :g, :m, :s, :l, :p, :q)"""),
                  {"b": bet_id, "g": leg.game_id, "m": leg.market, "s": leg.side, "l": leg.line, "p": leg.price,
                   "q": iso(q.fetched_at) if q else None})
    _ledger(c, entry_id, now, "STAKE", -slip.stake_cents, int(bet_id))
    return int(bet_id)


def place_bet(engine, contest_id: int, user_id: str, slip: Slip, now: datetime,
              board: Mapping[tuple, Quote] | None = None, phase: str = "pregame") -> dict:
    """Validate and place a slip atomically: lock the entry, re-check everything against live DB state, debit the stake, store the
    bet and legs (with the exact line / price / quote time the bettor got). A retry with the same idempotency key returns the
    original bet and moves no money. Raises SlipError / ContestError; on any error nothing is written."""
    with engine.begin() as c:
        rules, entry_id, balance, status = _open_entry(c, contest_id, user_id)
        dup = c.execute(text("SELECT id FROM contest_bet WHERE entry_id = :e AND idempotency_key = :k"),
                        {"e": entry_id, "k": slip.idempotency_key}).first()
        if dup:
            return _bet_dict(c, int(dup[0]))
        if status != "active":
            raise ContestError("ELIMINATED", "this entry is out of the contest")
        games = _games_for(c, contest_id, slip.legs)
        validate_slip(slip, rules, balance, _open_risk(c, entry_id), now, games, board)
        _hedge_check(c, entry_id, slip.legs)
        if board is not None:
            model = sgp.build_group_model(slip.legs, board, rules)
            if model is not None:
                slip = replace(slip, group_model=model)
        if phase == "pregame" and any(games[l.game_id].is_live for l in slip.legs):
            phase = "live"
        if slip.boost:
            _consume_boost(c, entry_id)
        boost_bp, quoted = _boost_figures(slip, rules)
        return _bet_dict(c, _insert_bet(c, entry_id, slip, now, phase, board, boost_bp=boost_bp, boosted_payout_cents=quoted))


def place_round_robin(engine, contest_id: int, user_id: str, picks: Sequence[Leg], sizes: Sequence[int], unit_cents: int,
                      key: str, now: datetime, board: Mapping[tuple, Quote] | None = None, phase: str = "pregame",
                      boost: bool = False) -> list[dict]:
    """Place a round robin: every k-leg parlay of `picks` for each k in `sizes`, `unit_cents` each, ALL or NOTHING in one
    transaction, tied together by group id `key`. A retry with the same key returns the original parlays and moves no money."""
    with engine.begin() as c:
        rules, entry_id, balance, status = _open_entry(c, contest_id, user_id)
        dup = c.execute(text("SELECT id FROM contest_bet WHERE entry_id = :e AND group_id = :g ORDER BY id"), {"e": entry_id, "g": key}).all()
        if dup:
            return _bet_dicts(c, [int(r[0]) for r in dup])
        if status != "active":
            raise ContestError("ELIMINATED", "this entry is out of the contest")
        if boost:
            raise SlipError("BOOST_KIND", "profit boosts apply to straights and parlays only, not teasers or round robins")
        games = _games_for(c, contest_id, picks)
        slips = validate_round_robin(picks, sizes, unit_cents, rules, balance, _open_risk(c, entry_id), now,
                                     games, board)
        _hedge_check(c, entry_id, picks)
        if phase == "pregame" and any(games[p.game_id].is_live for p in picks):
            phase = "live"
        if boost:
            _consume_boost(c, entry_id)
        ids = []
        for n, sl in enumerate(slips):
            parlay = Slip("parlay", sl.legs, sl.stake_cents, f"{key}#{n}", boost=boost)
            boost_bp, quoted = _boost_figures(parlay, rules)
            ids.append(_insert_bet(c, entry_id, parlay, now, phase, board, key, boost_bp, quoted))
        return _bet_dicts(c, ids)


# ------------------------------------------------------------------------------------------------------------ settling

def _grade_open_legs(c, game_id: int, home: int | None, away: int | None, now: datetime) -> None:
    rows = c.execute(text("""SELECT l.id, l.market, l.side, l.line, l.price, b.teaser_points
                             FROM contest_leg l JOIN contest_bet b ON b.id = l.bet_id
                             WHERE l.game_id = :g AND l.result IS NULL"""), {"g": game_id}).all()
    if not rows:
        return
    # Grading itself is unchanged (grade_leg per leg, in Python); the writes are batched into ONE
    # UPDATE with a CASE per leg instead of one UPDATE per leg. graded_at is the same `now` for all.
    params: dict = {"t": iso(now)}
    whens = []
    for i, (lid, market, side, line, price, tp) in enumerate(rows):
        result = "void" if home is None else grade_leg(Leg(game_id, market, side, line, int(price), float(tp or 0)), home, away)
        params[f"r{i}"], params[f"i{i}"] = result, lid
        whens.append(f"WHEN :i{i} THEN :r{i}")
    in_list = ", ".join(f":i{i}" for i in range(len(rows)))
    c.execute(text(f"UPDATE contest_leg SET result = CASE id {' '.join(whens)} END, graded_at = :t "
                   f"WHERE id IN ({in_list})"), params)


def _settle_ready(c, contest_id: int, now: datetime) -> list[int]:
    """Settle every pending bet in the contest that its legs now decide; credit the ledger; eliminate busted entries."""
    rules = _rules(c, contest_id)
    bets = c.execute(text("""SELECT b.id, b.entry_id, b.kind, b.stake_cents, b.teaser_points, b.ticket_price, b.group_model, b.group_id, b.boost_bp FROM contest_bet b
                             JOIN contest_entry e ON e.id = b.entry_id
                             WHERE e.contest_id = :c AND b.status = 'pending' ORDER BY b.id"""), {"c": contest_id}).all()
    settled, touched = [], set()
    # Every pending bet's legs in ONE query, grouped in Python -- this ran one leg query per pending bet.
    legs_by_bet: dict[int, list] = {}
    if bets:
        leg_stmt = text("""SELECT bet_id, game_id, market, side, line, price, result FROM contest_leg
                           WHERE bet_id IN :ids ORDER BY bet_id, id""").bindparams(sa.bindparam("ids", expanding=True))
        for row in c.execute(leg_stmt, {"ids": [int(b[0]) for b in bets]}).all():
            legs_by_bet.setdefault(int(row[0]), []).append(row[1:])
    for bet_id, entry_id, kind, stake, tp, ticket, group_model_raw, group_id, boost_bp in bets:
        graded = [(Leg(g, m, s, ln, int(p), float(tp or 0)), r) for g, m, s, ln, p, r in legs_by_bet.get(int(bet_id), [])]
        gm = json.loads(group_model_raw) if group_model_raw else None
        out = settle_bet(kind, int(stake), graded, rules, int(ticket) if ticket is not None else None, boost_bp=int(boost_bp or 0), group_model=gm)
        if out is None:
            continue
        c.execute(text("UPDATE contest_bet SET status = :s, payout_cents = :p, settled_at = :t WHERE id = :i"),
                  {"s": out.status, "p": out.payout_cents, "t": iso(now), "i": bet_id})
        if out.payout_cents > 0:
            _ledger(c, entry_id, now, "PAYOUT" if out.status == "won" else "REFUND", out.payout_cents, bet_id)
        if int(boost_bp or 0) > 0 and out.status in ("push", "void"):
            if group_id is None:
                _restore_boost(c, entry_id)
            else:
                # a round robin restores only when the WHOLE placement pushed or voided: any parlay still open,
                # won, lost or cashed out means the boost was used
                live = c.execute(text("""SELECT COUNT(*) FROM contest_bet WHERE entry_id = :e AND group_id = :g
                                         AND status IN ('pending', 'won', 'lost', 'cashed_out')"""),
                                 {"e": entry_id, "g": group_id}).scalar_one()
                if not live:
                    _restore_boost(c, entry_id)
        settled.append(int(bet_id))
        touched.add(entry_id)
    for entry_id in touched:
        _eliminate_if_bust(c, entry_id, rules, now)
    return settled


def _eliminate_if_bust(c, entry_id: int, rules: ContestRules, now: datetime) -> bool:
    """Out when the balance cannot cover the smallest thing left to play (one blackjack chip when the lifeline is on, else the minimum
    stake) AND nothing is pending AND no blackjack hand is open."""
    bal, status = c.execute(text("SELECT balance_cents, status FROM contest_entry WHERE id = :e"), {"e": entry_id}).one()
    floor = rules.blackjack_min_chip_cents if rules.blackjack_enabled else rules.min_stake_cents
    if status != "active" or bal >= floor:
        return False
    if c.execute(text("SELECT COUNT(*) FROM contest_bet WHERE entry_id = :e AND status = 'pending'"), {"e": entry_id}).scalar_one():
        return False
    if c.execute(text("SELECT COUNT(*) FROM contest_blackjack WHERE entry_id = :e AND status = 'open'"), {"e": entry_id}).scalar_one():
        return False
    c.execute(text("UPDATE contest_entry SET status = 'eliminated', eliminated_at = :t WHERE id = :e"), {"t": iso(now), "e": entry_id})
    return True


def settle_game(engine, game_id: int, home_score: int, away_score: int, now: datetime) -> list[int]:
    """Record a final score, grade its open legs and settle whatever that decides. Idempotent for the same score; a DIFFERENT score
    for an already-final game is refused (a correction needs a human: see `adjust`). Returns the settled bet ids."""
    with engine.begin() as c:
        g = c.execute(text("SELECT contest_id, status, home_score, away_score FROM contest_game WHERE id = :g"), {"g": game_id}).first()
        if g is None:
            raise ContestError("NO_GAME", f"game {game_id} not found")
        contest_id, status, hs, as_ = g
        if status == "void":
            raise ContestError("GAME_VOID", "game was voided")
        if status == "final" and (hs, as_) != (home_score, away_score):
            raise ContestError("SCORE_MISMATCH", f"game {game_id} is already final at {hs}-{as_}")
        c.execute(text("UPDATE contest_game SET status = 'final', home_score = :h, away_score = :a WHERE id = :g"),
                  {"h": home_score, "a": away_score, "g": game_id})
        _grade_open_legs(c, game_id, home_score, away_score, now)
        return _settle_ready(c, contest_id, now)


def void_game(engine, game_id: int, now: datetime) -> list[int]:
    """Postponed / cancelled: every open leg on the game is void (refund / drop out of its parlay or teaser)."""
    with engine.begin() as c:
        g = c.execute(text("SELECT contest_id, status FROM contest_game WHERE id = :g"), {"g": game_id}).first()
        if g is None:
            raise ContestError("NO_GAME", f"game {game_id} not found")
        if g[1] == "final":
            raise ContestError("GAME_FINAL", "a final game cannot be voided")
        c.execute(text("UPDATE contest_game SET status = 'void' WHERE id = :g"), {"g": game_id})
        _grade_open_legs(c, game_id, None, None, now)
        return _settle_ready(c, g[0], now)


def adjust(engine, entry_id: int, amount_cents: int, note: str, now: datetime) -> int:
    """Admin correction: a signed ledger row. Never edits history. Returns the new balance."""
    if not note.strip():
        raise ContestError("NOTE_REQUIRED", "an adjustment needs a reason")
    with engine.begin() as c:
        return _ledger(c, entry_id, now, "ADJUST", amount_cents, note=note.strip())


# ------------------------------------------------------------------------------------------------------------ cashing out

def _open_bets_for_cashout(c, entry_id: int, bet_ids: list[int]) -> list[tuple[int, str, int, list[Leg], tuple[str | None, ...], int | None, object]]:
    """-> [(bet id, kind, stake, legs, results, ticket price, group model)] for the entry's PENDING bets among
    `bet_ids`; anything else refuses. Ticket price and group model ride along because a same-game parlay's
    cash-out payout is priced from its stored placement figures, exactly as settlement prices it."""
    if not bet_ids:
        return []
    # Bets and legs are fetched batched (two queries); the checks below still run in the caller's order, so
    # which refusal fires first is unchanged.
    bet_stmt = text("SELECT id, kind, stake_cents, status, teaser_points, ticket_price, group_model FROM contest_bet WHERE id IN :ids AND entry_id = :e").bindparams(
        sa.bindparam("ids", expanding=True))
    bets_by_id = {int(r[0]): r[1:] for r in c.execute(bet_stmt, {"ids": [int(b) for b in bet_ids], "e": entry_id}).all()}
    leg_stmt = text("SELECT bet_id, game_id, market, side, line, price, result FROM contest_leg WHERE bet_id IN :ids ORDER BY bet_id, id").bindparams(
        sa.bindparam("ids", expanding=True))
    legs_by_id: dict[int, list] = {}
    for row in c.execute(leg_stmt, {"ids": [int(b) for b in bet_ids]}).all():
        legs_by_id.setdefault(int(row[0]), []).append(row[1:])
    out = []
    for bid in bet_ids:
        b = bets_by_id.get(int(bid))
        if b is None:
            raise ContestError("NO_BET", f"bet {bid} not found")
        if b[2] != "pending":
            raise ContestError("NOT_PENDING", f"bet {bid} is already {b[2]}")
        rows = legs_by_id.get(int(bid), [])
        legs = [Leg(g, m, sd, ln, int(pr), float(b[3] or 0)) for g, m, sd, ln, pr, _ in rows]
        results = tuple(res for _, _, _, _, _, res in rows)
        ticket = int(b[4]) if b[4] is not None else None
        gm = json.loads(b[5]) if b[5] else None
        out.append((int(bid), b[0], int(b[1]), legs, results, ticket, gm))
    return out


def _offers(c, contest_id: int, rules: ContestRules, bets, now: datetime, board) -> list[tuple[int, CashoutOffer]]:
    games = _games_for(c, contest_id, [leg for _, _, _, legs, *_ in bets for leg in legs])
    return [(bid, cashout_offer(kind, stake, legs, board, rules, games, now, leg_results=results,
                                ticket_price=ticket, group_model=gm))
            for bid, kind, stake, legs, results, ticket, gm in bets]


def cashout_quote(engine, contest_id: int, user_id: str, bet_ids: list[int], now: datetime, board: Mapping[tuple, Quote]) -> int:
    """Read-only: what cashing out these bets would pay right now, in cents. Raises CashoutRefused (the UI shows the reason)."""
    with engine.connect() as c:
        rules = _rules(c, contest_id)
        row = c.execute(text("SELECT id FROM contest_entry WHERE contest_id = :c AND user_id = :u"), {"c": contest_id, "u": user_id}).first()
        if row is None:
            raise ContestError("NOT_ENTERED", "join the contest first")
        return sum(o.cents for _, o in _offers(c, contest_id, rules, _open_bets_for_cashout(c, int(row[0]), bet_ids), now, board))


def cash_out(engine, contest_id: int, user_id: str, bet_ids: list[int], expected_cents: int, now: datetime,
             board: Mapping[tuple, Quote]) -> list[dict]:
    """Sell open bets back at the current value, ALL OR NOTHING in one transaction (a round robin passes every parlay in its group).

    The caller names the value it was shown; if the board moved so the total differs, nothing is written and CashoutRefused
    VALUE_CHANGED carries the new one, exactly like a price change on placing. A cashed-out bet is closed: its legs are voided (so a
    later score never settles it), the ledger gets one CASHOUT credit, and it is never paid again."""
    with engine.begin() as c:
        rules, entry_id, _balance, status = _open_entry(c, contest_id, user_id)
        if status != "active":
            raise ContestError("ELIMINATED", "this entry is out of the contest")
        offers = _offers(c, contest_id, rules, _open_bets_for_cashout(c, entry_id, bet_ids), now, board)
        total = sum(o.cents for _, o in offers)
        if total != int(expected_cents):
            raise CashoutRefused("VALUE_CHANGED", "the cash-out value moved", {"cents": total})
        for bid, o in offers:
            c.execute(text("UPDATE contest_bet SET status = 'cashed_out', payout_cents = :p, settled_at = :t WHERE id = :b"),
                      {"p": o.cents, "t": iso(now), "b": bid})
            c.execute(text("UPDATE contest_leg SET result = 'void', graded_at = :t WHERE bet_id = :b AND result IS NULL"), {"t": iso(now), "b": bid})
            if o.cents > 0:
                _ledger(c, entry_id, now, "CASHOUT", o.cents, bid, note="cash out")
        return _bet_dicts(c, [bid for bid, _ in offers])


# ------------------------------------------------------------------------------------------------------------ reading

def reconcile(engine, contest_id: int) -> list[dict]:
    """Entries whose cached balance differs from the ledger sum, or that went negative. Empty list = books balance."""
    with engine.connect() as c:
        rows = c.execute(text("""SELECT e.id, e.user_id, e.balance_cents, COALESCE(SUM(l.amount_cents), 0)
                                 FROM contest_entry e LEFT JOIN contest_ledger l ON l.entry_id = e.id
                                 WHERE e.contest_id = :c GROUP BY e.id, e.user_id, e.balance_cents"""), {"c": contest_id}).all()
    return [{"entry_id": i, "user_id": u, "balance_cents": int(b), "ledger_sum_cents": int(s)} for i, u, b, s in rows if int(b) != int(s) or int(b) < 0]


def leaderboard(engine, contest_id: int) -> list[dict]:
    """Ranked by bankroll = balance + stakes still at risk. Shows no picks, only totals and the settled record."""
    with engine.connect() as c:
        rows = c.execute(text("""SELECT e.id, e.display_name, e.balance_cents, e.status, e.user_id,
                  COALESCE(SUM(CASE WHEN b.status = 'pending' THEN b.stake_cents ELSE 0 END), 0),
                  COALESCE(SUM(CASE WHEN b.status = 'won' OR (b.status = 'cashed_out' AND b.payout_cents > b.stake_cents) THEN 1 ELSE 0 END), 0),
                  COALESCE(SUM(CASE WHEN b.status = 'lost' OR (b.status = 'cashed_out' AND b.payout_cents < b.stake_cents) THEN 1 ELSE 0 END), 0),
                  COALESCE(SUM(CASE WHEN b.status IN ('push', 'void') OR (b.status = 'cashed_out' AND b.payout_cents = b.stake_cents) THEN 1 ELSE 0 END), 0)
                  FROM contest_entry e LEFT JOIN contest_bet b ON b.entry_id = e.id
                  WHERE e.contest_id = :c GROUP BY e.id, e.display_name, e.balance_cents, e.status, e.user_id"""), {"c": contest_id}).all()
    out = [{"entry_id": i, "user_id": uid, "display_name": n, "balance_cents": int(bal), "open_risk_cents": int(risk), "bankroll_cents": int(bal) + int(risk),
            "status": st, "won": int(w), "lost": int(lo), "pushed": int(p)} for i, n, bal, st, uid, risk, w, lo, p in rows]
    out.sort(key=lambda r: (-r["bankroll_cents"], r["display_name"].lower()))
    # equal bankrolls share a rank (1, 1, 3): the order inside a tie is only alphabetical, so it must not read as a ranking
    for i, r in enumerate(out):
        r["rank"] = out[i - 1]["rank"] if i and r["bankroll_cents"] == out[i - 1]["bankroll_cents"] else i + 1
        r["tied"] = (i > 0 and r["bankroll_cents"] == out[i - 1]["bankroll_cents"]) or (i + 1 < len(out) and r["bankroll_cents"] == out[i + 1]["bankroll_cents"])
    return out


def log_admin(engine, contest_id: int, actor: str, action: str, detail: dict, now: datetime) -> None:
    """Every organiser action leaves a row: who, what, when. Append-only."""
    with engine.begin() as c:
        c.execute(text("INSERT INTO contest_admin_log (contest_id, ts, actor, action, detail_json) VALUES (:c, :t, :a, :x, :d)"),
                  {"c": contest_id, "t": iso(now), "a": actor, "x": action, "d": json.dumps(detail, sort_keys=True)})


def admin_log(engine, contest_id: int, limit: int = 100) -> list[dict]:
    with engine.connect() as c:
        rows = c.execute(text("SELECT ts, actor, action, detail_json FROM contest_admin_log WHERE contest_id = :c ORDER BY id DESC LIMIT :n"),
                         {"c": contest_id, "n": limit}).all()
    return [{"ts": r[0], "actor": r[1], "action": r[2], "detail": json.loads(r[3] or "{}")} for r in rows]


RULE_SWITCHES = ("halftime_enabled", "live_enabled", "cashout_enabled", "alt_lines_enabled", "sgp_enabled", "blackjack_enabled", "engine_armed")


def set_rule_switches(engine, contest_id: int, changes: dict) -> ContestRules:
    """Flip on / off switches in the contest's stored rules (only the booleans in RULE_SWITCHES; numbers are never edited here)."""
    import dataclasses
    bad = [k for k in changes if k not in RULE_SWITCHES or not isinstance(changes[k], bool)]
    if bad:
        raise ContestError("BAD_RULE", f"not a switch: {bad}")
    with engine.begin() as c:
        rules = _rules(c, contest_id)
        new = dataclasses.replace(rules, **changes)
        c.execute(text("UPDATE contest SET rules_json = :r WHERE id = :c"), {"r": new.to_json(), "c": contest_id})
    return new


def pass_state(engine, contest_id: int, pass_kind: str) -> dict | None:
    """The cadence bookkeeping row for one scheduled pass (contest/cadence.py): when it last ran, and at which tier."""
    with engine.connect() as c:
        row = c.execute(text("SELECT last_run_at, tier FROM contest_pass_state WHERE contest_id = :c AND pass_kind = :k"),
                        {"c": contest_id, "k": pass_kind}).first()
    return None if row is None else {"last_run_at": row[0], "tier": row[1]}


def record_pass(engine, contest_id: int, pass_kind: str, tier: str, now: datetime) -> None:
    """Stamp a scheduled pass's run (upsert on the (contest, pass kind) key, the write_quotes pattern)."""
    with engine.begin() as c:
        c.execute(text("""INSERT INTO contest_pass_state (contest_id, pass_kind, last_run_at, tier, updated_at)
                          VALUES (:c, :k, :t, :tier, :t)
                          ON CONFLICT (contest_id, pass_kind)
                          DO UPDATE SET last_run_at = excluded.last_run_at, tier = excluded.tier, updated_at = excluded.updated_at"""),
                  {"c": contest_id, "k": pass_kind, "t": iso(now), "tier": tier})


def has_pending_bets_on_final_games(engine, contest_id: int) -> bool:
    """A game marked final whose bets are still pending: settlement was interrupted, and the cadence guard forces a pass."""
    with engine.connect() as c:
        row = c.execute(text("""SELECT 1 FROM contest_bet b JOIN contest_leg l ON l.bet_id = b.id
                                JOIN contest_game g ON g.id = l.game_id
                                WHERE g.contest_id = :c AND g.status = 'final' AND b.status = 'pending' LIMIT 1"""),
                        {"c": contest_id}).first()
    return row is not None


def set_status(engine, contest_id: int, status: str) -> None:
    """open | closed. A closed contest refuses new bets (placing checks it); settling and cash-out of existing bets are unaffected."""
    if status not in ("open", "closed"):
        raise ContestError("BAD_STATUS", "status is open or closed")
    with engine.begin() as c:
        c.execute(text("UPDATE contest SET status = :s WHERE id = :c"), {"s": status, "c": contest_id})


def invites_of(engine, contest_id: int) -> list[dict]:
    with engine.connect() as c:
        rows = c.execute(text("SELECT code, max_uses, uses FROM contest_invite WHERE contest_id = :c ORDER BY created_at, code"), {"c": contest_id}).all()
    return [{"code": r[0], "max_uses": int(r[1]), "uses": int(r[2])} for r in rows]


def entries_of(engine, contest_id: int) -> list[dict]:
    with engine.connect() as c:
        rows = c.execute(text("""SELECT id, user_id, display_name, balance_cents, status, name_changes, joined_at FROM contest_entry
                              WHERE contest_id = :c ORDER BY id"""), {"c": contest_id}).all()
    return [{"entry_id": int(r[0]), "user_id": r[1], "display_name": r[2], "balance_cents": int(r[3]), "status": r[4], "name_changes": int(r[5]), "joined_at": r[6]} for r in rows]


def bankroll_history(engine, contest_id: int, user_id: str) -> list[dict]:
    """The player's bankroll (balance plus stakes at risk) after each event that changed it, oldest first: the starting bankroll, every bet
    as it settles (payout minus stake: a loss is just the stake), cash outs, adjustments and blackjack results. Placing a bet moves money
    from balance to risk, so it does not change the bankroll and is not a point."""
    with engine.connect() as c:
        e = c.execute(text("SELECT id FROM contest_entry WHERE contest_id = :c AND user_id = :u"), {"c": contest_id, "u": user_id}).first()
        if e is None:
            return []
        events: list[tuple[str, int, int]] = []        # (ts, order, delta)
        for ts, kind, amt, bet_id in c.execute(text("SELECT ts, kind, amount_cents, bet_id FROM contest_ledger WHERE entry_id = :e ORDER BY id"), {"e": e[0]}).all():
            if kind in ("START", "ADJUST", "BJ_PAYOUT", "BJ_STAKE"):
                events.append((ts, 0, int(amt)))
        for ts, stake, payout in c.execute(text("SELECT settled_at, stake_cents, payout_cents FROM contest_bet WHERE entry_id = :e AND settled_at IS NOT NULL ORDER BY settled_at, id"), {"e": e[0]}).all():
            events.append((ts, 1, int(payout or 0) - int(stake)))
    events.sort(key=lambda x: (x[0], x[1]))
    out, total = [], 0
    for ts, _o, d in events:
        total += d
        out.append({"ts": ts, "cents": total})
    return out


def entry_of(engine, contest_id: int, user_id: str) -> dict | None:
    """The player's own entry (balance, name, renames used, status), or None before they join."""
    with engine.connect() as c:
        r = c.execute(text("""SELECT id, display_name, balance_cents, status, name_changes, boosts_remaining FROM contest_entry
                              WHERE contest_id = :c AND user_id = :u"""), {"c": contest_id, "u": user_id}).first()
    return None if r is None else {"entry_id": int(r[0]), "display_name": r[1], "balance_cents": int(r[2]), "status": r[3],
                                  "name_changes": int(r[4]), "boosts_remaining": int(r[5] or 0)}


def bets_of(engine, contest_id: int, user_id: str) -> list[dict]:
    """Every bet the player has placed, newest first, with its legs (the player always sees their own picks)."""
    with engine.connect() as c:
        ids = [int(r[0]) for r in c.execute(text("""SELECT b.id FROM contest_bet b JOIN contest_entry e ON e.id = b.entry_id
                                                  WHERE e.contest_id = :c AND e.user_id = :u ORDER BY b.id DESC"""), {"c": contest_id, "u": user_id}).all()]
        return _bet_dicts(c, ids)


def contest_by_slug(engine, slug: str) -> dict | None:
    with engine.connect() as c:
        r = c.execute(text("SELECT id, name, status, rules_json FROM contest WHERE slug = :s"), {"s": slug}).first()
    return None if r is None else {"id": int(r[0]), "name": r[1], "status": r[2], "rules": ContestRules.from_json(r[3])}


def contest_by_slug_id(engine, contest_id: int) -> dict:
    with engine.connect() as c:
        r = c.execute(text("SELECT id, name, status, rules_json FROM contest WHERE id = :i"), {"i": contest_id}).first()
    return {"id": int(r[0]), "name": r[1], "status": r[2], "rules": ContestRules.from_json(r[3])}


def games_of(engine, contest_id: int) -> list[dict]:
    with engine.connect() as c:
        rows = c.execute(text("""SELECT id, espn_event_id, away_team, home_team, commence_time, round_label, status, home_score, away_score, teams_json, state_json
                                 FROM contest_game WHERE contest_id = :c ORDER BY commence_time, id"""), {"c": contest_id}).mappings().all()
    return [dict(r) for r in rows]


def visible_bets(engine, contest_id: int, viewer_user_id: str, now: datetime) -> list[dict]:
    """Every bet in the contest as `viewer_user_id` may see it. The owner sees everything. Anyone else sees a leg only once its game
    has kicked off (a hidden leg is `{"hidden": True}`), and the stake / payout only once every leg is visible. This is the
    server-side half of 'picks are hidden until tip-off': the API must return THIS, never raw rows."""
    with engine.connect() as c:
        closed = {int(r[0]) for r in c.execute(text("SELECT h.game_id FROM contest_halftime h JOIN contest_game g ON g.id = h.game_id WHERE g.contest_id = :c AND h.state = 'closed'"), {"c": contest_id}).all()}
        bets = c.execute(text("""SELECT b.id, e.user_id, e.display_name, b.kind, b.stake_cents, b.payout_cents, b.status, b.placed_at, b.group_id, b.phase, b.boost_bp
                                 FROM contest_bet b JOIN contest_entry e ON e.id = b.entry_id
                                 WHERE e.contest_id = :c ORDER BY b.id"""), {"c": contest_id}).all()
        # Every leg of every bet in ONE query (this was one leg query per bet -- the feed's worst N+1).
        legs_by_bet: dict[int, list] = {}
        if bets:
            leg_stmt = text("""SELECT l.bet_id, l.game_id, l.market, l.side, l.line, l.price, l.result, g.commence_time, g.status
                               FROM contest_leg l JOIN contest_game g ON g.id = l.game_id
                               WHERE l.bet_id IN :ids ORDER BY l.bet_id, l.id""").bindparams(sa.bindparam("ids", expanding=True))
            for row in c.execute(leg_stmt, {"ids": [int(b[0]) for b in bets]}).all():
                legs_by_bet.setdefault(int(row[0]), []).append(row[1:])
        out = []
        for bet_id, user_id, name, kind, stake, payout, status, placed, group_id, phase, boost_bp in bets:
            mine = user_id == viewer_user_id
            legs = legs_by_bet.get(int(bet_id), [])
            shown, all_visible = [], True
            for gid, market, side, line, price, result, commence, gstatus in legs:
                # a halftime bet stays hidden until its window has closed (or the game is over), so nobody can copy a pick made at the break
                window_over = phase != "halftime" or gid in closed or gstatus in ("final", "void")
                if mine or (parse_ts(commence) <= now and window_over):
                    shown.append({"game_id": gid, "market": market, "side": side, "line": line, "price": price, "result": result})
                else:
                    shown.append({"hidden": True})
                    all_visible = False
            reveal_money = mine or all_visible
            out.append({"bet_id": bet_id, "owner": name, "mine": mine, "kind": kind, "status": status, "placed_at": placed, "group_id": group_id,
                        "boost_bp": int(boost_bp or 0), "stake_cents": stake if reveal_money else None, "payout_cents": payout if reveal_money else None, "legs": shown})
    return out
