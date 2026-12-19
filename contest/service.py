"""The contest's request layer: turns a signed-in player's request into engine calls and the engine's state into the JSON the page reads.

Everything here is pure orchestration over `contest.store` (no HTTP, no Flask, no Clerk): the Flask blueprint in `contest/api.py` hands
it a user id it has already authenticated, a body it has parsed, and the server clock. Every mutating call returns the player's fresh
feed, so the page replaces its state wholesale instead of merging partial responses.

Two rules this file exists to keep:
  * the client never names a price. A pick carries the line / price the player SAW; the engine checks it against the stored board and
    refuses with PRICE_CHANGED (carrying the current price) when it moved;
  * nobody sees another player's pick before its game kicks off: the pool comes from `store.visible_bets`, never from raw rows.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta
from typing import Any

import sqlalchemy.exc as sa_exc

from contest import bridge as bridge_mod, chat, freshness, halftime, snapshots, store
from contest.cashout import CashoutRefused
from contest.rules import ContestRules
from contest.slips import LIVE_QUOTE_SOURCES, Leg, Slip, SlipError, live_closed, live_quote_unavailable, win_decimal
from contest.odds import boosted_payout_cents, payout_cents


class RequestError(Exception):
    """A request the contest refuses. `http` is the status the API answers with; `code` is machine-readable; `detail` carries data the page needs."""

    def __init__(self, http: int, code: str, message: str = "", detail: dict | None = None):
        super().__init__(f"{code}: {message}" if message else code)
        self.http, self.code, self.message, self.detail = http, code, message, detail or {}

    def body(self) -> dict:
        return {"error": {"code": self.code, "message": self.message, "detail": self.detail}}


# engine error code -> HTTP status; anything unlisted is a 400
_HTTP = {"NOT_ENTERED": 403, "ELIMINATED": 403, "CONTEST_CLOSED": 409, "PRICE_CHANGED": 409, "QUOTE_STALE": 409, "QUOTE_UNAVAILABLE": 409, "VALUE_CHANGED": 409, "GAME_CLOSED": 409,
         "HEDGE_BOTH_SIDES": 409,
         "INVITE_INVALID": 403, "NAME_TAKEN": 409, "NO_BET": 404, "NOT_PENDING": 409, "NO_QUOTE": 409}


def _wrap(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except (SlipError, CashoutRefused) as e:
        raise RequestError(_HTTP.get(e.code, 400), e.code, e.message, e.detail) from e
    except store.ContestError as e:
        raise RequestError(_HTTP.get(e.code, 400), e.code, getattr(e, "message", str(e))) from e
    except Exception as e:                       # name validation and the like
        code = getattr(e, "code", None)
        if code:
            raise RequestError(_HTTP.get(code, 400), code, getattr(e, "message", str(e))) from e
        raise


def contest_or_404(engine, slug: str) -> dict:
    c = store.contest_by_slug(engine, slug)
    if c is None:
        raise RequestError(404, "NO_CONTEST", f"no contest {slug!r}")
    return c


# ------------------------------------------------------------------------------------------------------------ JSON shapes

def rules_json(r: ContestRules) -> dict:
    return {
        "startBankrollCents": r.start_bankroll_cents, "minStakeCents": r.min_stake_cents, "maxStakeBp": r.max_stake_bp,
        "parlayMinLegs": r.parlay_min_legs, "parlayMaxLegs": r.parlay_max_legs, "teaserMinLegs": r.teaser_min_legs, "teaserMaxLegs": r.teaser_max_legs,
        "roundRobinMinPicks": r.round_robin_min_picks, "roundRobinMaxPicks": r.round_robin_max_picks, "roundRobinMaxParlays": r.round_robin_max_parlays,
        "roundRobinMinUnitCents": r.round_robin_min_unit_cents, "closeBufferMin": r.close_buffer_min,
        "blackjackEnabled": r.blackjack_enabled, "blackjackThresholdCents": r.blackjack_threshold_cents, "blackjackMinChipCents": r.blackjack_min_chip_cents,
        "cashoutEnabled": r.cashout_enabled, "cashoutMarginBp": r.cashout_margin_bp,
        "cashoutSigma": {"spread": r.cashout_sigma("spread"), "total": r.cashout_sigma("total")},
        "halftimeEnabled": r.halftime_enabled, "halftimeMaxStakeBp": r.halftime_max_stake_bp,
        "liveEnabled": r.live_enabled, "liveCloseClockS": r.live_close_clock_s, "engineArmed": r.engine_armed,
        "altLinesEnabled": r.alt_lines_enabled, "altMarginBp": r.alt_margin_bp, "altMaxPoints": r.alt_max_points,
        "keyWeights": {str(k): v for k, v in r.key_weights().items()},
        "sgpEnabled": r.sgp_enabled, "sgpMarginBp": r.sgp_margin_bp, "sgpRhoBp": round(r.sgp_rho("spread") * 10_000), "sgpRhoMlBp": round(r.sgp_rho("ml") * 10_000), "sgpRhoCurve": (r.sport == "ncaaf" and r.sgp_rho_bp is None),
        "profitBoostsPerPlayer": r.profit_boosts_per_player, "profitBoostBp": r.profit_boost_bp,
        "teaser": {f"{pts:.1f}": {str(n): a for n, a in row.items()} for pts, row in r.teaser_table().items()},
    }


def _live_state(g: dict) -> dict | None:
    """The stored ESPN state blob, when ESPN has reported the game started (a reported state carries the scores)."""
    if not g.get("state_json"):
        return None
    try:
        st = json.loads(g["state_json"])
    except (TypeError, ValueError):
        return None
    return st if isinstance(st, dict) and "home_score" in st else None


def _game_status(g: dict, now: datetime) -> str:
    # Status keys off ESPN's stored state, never the wall clock (owner rule 2026-12-12, as amended):
    # a game whose listed kickoff has passed but which ESPN still reports as scheduled stays pre-game
    # here, and only a stored live state makes it live. `now` stays in the signature for the caller.
    if g["status"] == "final":
        return "final"
    if g["status"] == "void":
        return "void"
    return "live" if _live_state(g) is not None else "scheduled"


def games_json(engine, contest_id: int, now: datetime) -> list[dict]:
    rules = store.contest_by_slug_id(engine, contest_id)["rules"]
    board = store.load_board(engine, contest_id)
    window = halftime.open_games(engine, contest_id)
    out = []
    for g in store.games_of(engine, contest_id):
        teams = json.loads(g["teams_json"]) if g["teams_json"] else {}
        team = lambda side: {"abbr": (teams.get(side) or {}).get("abbr") or (g[f"{side}_team"] or "")[:4].upper(), "name": g[f"{side}_team"] or "",
                             "full": (teams.get(side) or {}).get("full") or (g[f"{side}_team"] or ""),
                             "conference": (teams.get(side) or {}).get("conference"),
                             "conferenceShort": (teams.get(side) or {}).get("conference_short"),
                             "espnId": (teams.get(side) or {}).get("espn_id"), "rank": (teams.get(side) or {}).get("rank")}
        q = lambda m, s: board.get((g["id"], m, s))
        sh, sa_ = q("spread", "home"), q("spread", "away")
        to, tu = q("total", "over"), q("total", "under")
        mh, ma = q("ml", "home"), q("ml", "away")
        status = _game_status(g, now)

        def shown(qa, qb) -> bool:
            """Both sides stored -- and on a LIVE game, both sides priced by a live pass. A live game whose stored
            quote for a market is still the pregame one must not display it next to the live score (the Dec 18,
            2026 FAU game: pick'em prices beside a 28-0 halftime score). Placement already refuses such a quote
            (contest.slips LIVE_QUOTE_SOURCES); this is the same rule on the display side, so the board never
            shows a price nobody may bet. A live quote that has reached the 80 s availability cutoff
            (contest.slips LIVE_QUOTE_AVAILABILITY_CUTOFF_S) is likewise not shown: it is unavailable, and the
            board must not display a price placement would suspend. Pregame and final display are untouched."""
            if qa is None or qb is None:
                return False
            if status != "live":
                return True
            return (qa.source in LIVE_QUOTE_SOURCES and qb.source in LIVE_QUOTE_SOURCES
                    and not live_quote_unavailable(qa, now) and not live_quote_unavailable(qb, now))

        row = {"id": g["id"], "round": g["round_label"] or "Games", "commence": store.parse_ts(g["commence_time"]).strftime("%Y-%m-%dT%H:%M:%SZ"),
               "status": status, "away": team("away"), "home": team("home"),
               "spread": {"line": sh.line, "away": sa_.price, "home": sh.price} if shown(sh, sa_) else None,
               "total": {"line": to.line, "over": to.price, "under": tu.price} if shown(to, tu) else None,
               "ml": {"away": ma.price, "home": mh.price} if shown(mh, ma) else None}
        if g["id"] in window:
            row["halftime"] = {"open": True}
        st = json.loads(g["state_json"]) if g["state_json"] else None
        if st and row["status"] in ("live", "final"):
            period = st.get("period")
            row["state"] = {"homeScore": st.get("home_score", g["home_score"] or 0), "awayScore": st.get("away_score", g["away_score"] or 0),
                            "detail": st.get("detail") or ("Final" if row["status"] == "final" else "In play"),
                            **({"possession": st["possession"]} if st.get("possession") else {}),
                            **({"downDistance": st["down_distance"]} if st.get("down_distance") else {}),
                            **({"redZone": True} if st.get("red_zone") else {}),
                            **({"period": period} if period is not None else {}),
                            **({"clock": st["display_clock"]} if st.get("display_clock") is not None else {}),
                            **({"down": st["down"]} if st.get("down") is not None else {}),
                            **({"distance": st["distance"]} if st.get("distance") is not None else {}),
                            **({"fieldPos": st["field_pos"]} if st.get("field_pos") else {}),
                            **({"closed": live_closed(period, st.get("clock_s"), rules)} if row["status"] == "live" else {})}
        elif row["status"] == "final" and g["home_score"] is not None:
            row["state"] = {"homeScore": g["home_score"], "awayScore": g["away_score"], "detail": "Final"}
        out.append(row)
    return out


def _bet_json(b: dict, rules: ContestRules) -> dict:
    legs = [Leg(l["game_id"], l["market"], l["side"], l["line"], int(l["price"]), float(b["teaser_points"] or 0)) for l in b["legs"]]
    payout = payout_cents(int(b["stake_cents"]), win_decimal(b["kind"], legs, rules, b.get("ticket_price")))
    out = {"id": str(b["id"]), "kind": b["kind"], "groupId": b["group_id"], "stakeCents": int(b["stake_cents"]), "toWinCents": payout - int(b["stake_cents"]),
           "status": b["status"], "placedAt": b["placed_at"], "teaserPoints": float(b["teaser_points"] or 0),
           "legs": [{"gameId": l["game_id"], "market": l["market"], "side": l["side"], "line": l["line"], "price": int(l["price"]), "result": l["result"]} for l in b["legs"]]}
    if b["payout_cents"] is not None and b["status"] == "cashed_out":
        out["payoutCents"] = int(b["payout_cents"])
    if b.get("ticket_price") is not None:
        out["ticketPrice"] = int(b["ticket_price"])
    boost_bp = int(b.get("boost_bp") or 0)
    if boost_bp > 0:
        out["boosted"] = True
        out["boostBp"] = boost_bp
        out["toWinCents"] = boosted_payout_cents(payout, int(b["stake_cents"]), boost_bp) - int(b["stake_cents"])
        if b["payout_cents"] is not None and b["status"] in ("won", "push", "void"):
            out["payoutCents"] = int(b["payout_cents"])   # the true paid figure, so My Bets reads what settlement paid
    return out


def feed(engine, slug: str, user_id: str, now: datetime, suggested_name: str = "") -> dict:
    """Everything the page renders, for this player, at `now`. Works before the player has joined (they see the board and the standings)."""
    c = contest_or_404(engine, slug)
    cid, rules = c["id"], c["rules"]
    entry = store.entry_of(engine, cid, user_id)
    lb = store.leaderboard(engine, cid)
    mine = {r["user_id"] for r in lb if r["user_id"] == user_id}
    return {
        "name": c["name"], "sample": False, "rules": rules_json(rules), "nowIso": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "me": {"joined": entry is not None, "displayName": entry["display_name"] if entry else "", "suggestedName": suggested_name,
               "boostsRemaining": entry["boosts_remaining"] if entry else rules.profit_boosts_per_player},
        "balanceCents": entry["balance_cents"] if entry else 0,
        "history": store.bankroll_history(engine, cid, user_id),
        "games": games_json(engine, cid, now),
        "myBets": [_bet_json(b, rules) for b in store.bets_of(engine, cid, user_id)] if entry else [],
        "pool": [{"id": str(p["bet_id"]), "owner": p["owner"], "kind": p["kind"], "status": p["status"], "stakeCents": p["stake_cents"],
                  # The settlement record's own payout (contest_bet.payout_cents, via visible_bets), gated by the
                  # same reveal rule as the stake: null until every leg is visible. The pool's Settled column reads
                  # this and never recomputes a payout from prices, exactly as My Bets reads it for its own rows.
                  "payoutCents": p["payout_cents"],
                  "boosted": bool(p.get("boost_bp")),
                  "legs": [None if l.get("hidden") else {"gameId": l["game_id"], "market": l["market"], "side": l["side"], "line": l["line"], "price": l["price"], "result": l["result"]} for l in p["legs"]]}
                 for p in store.visible_bets(engine, cid, user_id, now) if not p["mine"]],
        "leaderboard": [{"rank": r["rank"], "name": r["display_name"], "bankrollCents": r["bankroll_cents"], "openRiskCents": r["open_risk_cents"],
                         "won": r["won"], "lost": r["lost"], "pushed": r["pushed"], "status": r["status"], **({"tied": True} if r["tied"] else {}), **({"mine": True} if r["user_id"] in mine else {})} for r in lb],
        "chat": {"unread": chat.unread_exists(engine, cid, user_id) if entry else False},
    }


def board(engine, slug: str, now: datetime) -> dict:
    """Public read-only board and standings for signed-out or non-member preview. Contains no pool or per-user data."""
    c = contest_or_404(engine, slug)
    cid, rules = c["id"], c["rules"]
    start = rules.start_bankroll_cents
    lb = store.leaderboard(engine, cid)
    return {
        "name": c["name"],
        "sample": False,
        "rules": rules_json(rules),
        "nowIso": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "games": games_json(engine, cid, now),
        "leaderboard": [
            {
                "rank": r["rank"],
                "name": r["display_name"],
                "bankrollCents": r["bankroll_cents"],
                "deltaCents": r["bankroll_cents"] - start,
                "won": r["won"],
                "lost": r["lost"],
                "pushed": r["pushed"],
                "status": r["status"],
                **({"tied": True} if r["tied"] else {}),
            }
            for r in lb
        ],
    }


def invite_check(engine, slug: str, code: str) -> dict:
    """Check whether an invite code is valid and has remaining uses for `slug`."""
    c = contest_or_404(engine, slug)
    return {"valid": store.invite_valid(engine, c["id"], (code or "").strip())}


# ------------------------------------------------------------------------------------------------------------ bridge

_BRIDGE_ROLES = {"participant", "admin"}
_NONCE_HASH_RE = re.compile(r"[0-9a-f]{64}")


def _bridge_profile(body: dict) -> dict:
    roles_raw = body.get("roles")
    roles = (
        {str(k)[:64]: v for k, v in roles_raw.items() if v in _BRIDGE_ROLES}
        if isinstance(roles_raw, dict)
        else {}
    )
    return {
        "suggestedName": str(body.get("suggestedName") or "")[:40],
        "emailVerified": bool(body.get("emailVerified")),
        "roles": roles,
    }


def _bridge_session_json(user_id: str, profile: dict) -> dict:
    return {
        "userId": user_id,
        "suggestedName": profile.get("suggestedName", ""),
        "emailVerified": bool(profile.get("emailVerified")),
        "roles": profile.get("roles") or {},
    }


def bridge_mint(engine, body: dict, now: datetime) -> dict:
    """Mint a one-time bridge code for a user id verified by beezy.fyi."""
    user_id = str(body.get("userId") or "").strip()
    if not user_id:
        raise RequestError(400, "BAD_REQUEST", "userId is required")
    nonce_hash = body.get("nonceHash")
    if nonce_hash is not None:
        if not isinstance(nonce_hash, str) or not _NONCE_HASH_RE.fullmatch(nonce_hash):
            raise RequestError(400, "BAD_REQUEST", "nonceHash must be a 64-char lowercase hex string")
    code = bridge_mod.mint_code(engine, user_id, _bridge_profile(body), now, nonce_hash=nonce_hash)
    return {"code": code, "expiresIn": bridge_mod.CODE_TTL_SECONDS}


def bridge_exchange(engine, body: dict, now: datetime) -> dict:
    """Exchange a one-time bridge code for a 60-day sliding session token."""
    code = str(body.get("code") or "").strip()
    if not code:
        raise RequestError(400, "BAD_REQUEST", "code is required")
    nonce = body.get("nonce")
    if nonce is not None and not isinstance(nonce, str):
        raise RequestError(400, "BAD_REQUEST", "nonce must be a string")
    got = bridge_mod.exchange_code(engine, code, now, nonce=nonce)
    if got is None:
        raise RequestError(401, "BRIDGE_CODE_INVALID", "that sign-in link has expired; start again from beezy.fyi")
    token, user_id, profile = got
    return {"token": token, **_bridge_session_json(user_id, profile)}


def bridge_validate(engine, body: dict, now: datetime) -> dict:
    """Validate a bridge session token and return the bound player profile."""
    token = str(body.get("token") or "").strip()
    if not token:
        raise RequestError(400, "BAD_REQUEST", "token is required")
    got = bridge_mod.validate_session(engine, token, now)
    if got is None:
        raise RequestError(401, "SESSION_INVALID", "sign in first")
    user_id, profile = got
    return _bridge_session_json(user_id, profile)


def bridge_revoke(engine, body: dict, now: datetime) -> dict:
    """Revoke a bridge session token."""
    token = str(body.get("token") or "").strip()
    if not token:
        raise RequestError(400, "BAD_REQUEST", "token is required")
    return {"revoked": bridge_mod.revoke_session(engine, token, now)}


def bridge_revoke_user(engine, body: dict, now: datetime) -> dict:
    """Revoke all active bridge sessions for a user."""
    user_id = str(body.get("userId") or "").strip()
    if not user_id:
        raise RequestError(400, "BAD_REQUEST", "userId is required")
    return {"revoked": bridge_mod.revoke_user_sessions(engine, user_id, now)}


# ------------------------------------------------------------------------------------------------------------ actions

def _legs(body: dict) -> list[Leg]:
    try:
        return [Leg(int(p["gameId"]), str(p["market"]), str(p["side"]), None if p.get("line") is None else float(p["line"]), int(p["price"]),
                    float(body.get("teaserPoints") or 0) if body.get("kind") == "teaser" else 0.0) for p in body.get("picks") or []]
    except (KeyError, TypeError, ValueError) as e:
        raise RequestError(400, "BAD_REQUEST", f"bad pick: {e}") from e


def place(engine, slug: str, user_id: str, body: dict, now: datetime) -> dict:
    """Place a slip. body = {kind, picks: [{gameId, market, side, line, price}], stakeCents, key, teaserPoints?, robinSizes?, ticketPrice?}."""
    c = contest_or_404(engine, slug)
    key = str(body.get("key") or "")
    if not key:
        raise RequestError(400, "BAD_REQUEST", "a slip needs an idempotency key")
    kind, legs = str(body.get("kind") or ""), _legs(body)
    boost = bool(body.get("boost"))
    try:
        stake = int(body["stakeCents"])
    except (KeyError, TypeError, ValueError) as e:
        raise RequestError(400, "BAD_REQUEST", "stakeCents is required") from e
    board = store.load_board(engine, c["id"])
    # Freshness guard (OPS-110): a pregame leg priced off a quote older than 5 minutes is re-verified against a
    # fresh pull of its game's pricing sources before anything is validated; the refreshed board is what the
    # slip is then checked against, and a leg no pull could re-verify refuses QUOTE_STALE here.
    board = _wrap(freshness.reverify, engine, c, legs, board, now)
    # a straight on a game whose halftime window is open is a halftime bet: it stays hidden from other players until the window closes
    phase = "halftime" if c["rules"].halftime_enabled and legs and kind == "straight" and all(l.game_id in halftime.open_games(engine, c["id"]) for l in legs) else "pregame"
    if kind == "round_robin":
        _wrap(store.place_round_robin, engine, c["id"], user_id, legs, [int(k) for k in body.get("robinSizes") or []], stake, key, now, board, boost=boost)
    elif kind == "straight" and len(legs) > 1:        # several straights on one slip: all or nothing is NOT promised, each is its own bet under key#n
        if boost:
            raise RequestError(400, "BOOST_SINGLE", "a profit boost applies to one bet at a time; place the straights one by one to boost them")
        for n, leg in enumerate(legs):
            _wrap(store.place_bet, engine, c["id"], user_id, Slip("straight", (leg,), stake, f"{key}#{n}"), now, board, phase)
    else:
        ticket = body.get("ticketPrice")
        _wrap(store.place_bet, engine, c["id"], user_id,
              Slip(kind, tuple(legs), stake, key, ticket_price=int(ticket) if ticket is not None else None, boost=boost), now, board, phase)
    return feed(engine, slug, user_id, now)


def join(engine, slug: str, user_id: str, body: dict, now: datetime) -> dict:
    c = contest_or_404(engine, slug)
    _wrap(store.join_contest, engine, c["id"], user_id, str(body.get("displayName") or ""), str(body.get("inviteCode") or "").strip(), now)
    return feed(engine, slug, user_id, now)


def rename(engine, slug: str, user_id: str, body: dict, now: datetime) -> dict:
    c = contest_or_404(engine, slug)
    _wrap(store.rename_entry, engine, c["id"], user_id, str(body.get("displayName") or ""), now)
    return feed(engine, slug, user_id, now)


def cash_out(engine, slug: str, user_id: str, body: dict, now: datetime) -> dict:
    """body = {betIds: [..], expectedCents}. The player names the value they were shown; a different current value refuses with VALUE_CHANGED."""
    c = contest_or_404(engine, slug)
    try:
        ids, expected = [int(i) for i in body.get("betIds") or []], int(body["expectedCents"])
    except (KeyError, TypeError, ValueError) as e:
        raise RequestError(400, "BAD_REQUEST", "betIds and expectedCents are required") from e
    if not ids:
        raise RequestError(400, "BAD_REQUEST", "no bets to cash out")
    _wrap(store.cash_out, engine, c["id"], user_id, ids, expected, now, store.load_board(engine, c["id"]))
    return feed(engine, slug, user_id, now)


# ------------------------------------------------------------------------------------------------------------ organiser

def _admin_state(engine, slug: str) -> dict:
    c = contest_or_404(engine, slug)
    cid = c["id"]
    try:
        snaps = snapshots.list_snapshots(slug)          # best-effort: an unreachable snapshot store never breaks the admin read
    except Exception:                                   # noqa: BLE001
        snaps = []
    return {"name": c["name"], "status": c["status"], "switches": {k: bool(getattr(c["rules"], k)) for k in store.RULE_SWITCHES}, "entries": store.entries_of(engine, cid), "invites": store.invites_of(engine, cid),
            "snapshots": snaps,
            "games": [{"id": g["id"], "away": g["away_team"], "home": g["home_team"], "commence": g["commence_time"], "status": g["status"],
                       "homeScore": g["home_score"], "awayScore": g["away_score"]} for g in store.games_of(engine, cid)],
            "ledgerMismatches": store.reconcile(engine, cid), "log": store.admin_log(engine, cid, 50)}


def admin_state(engine, slug: str) -> dict:
    return _admin_state(engine, slug)


def admin_action(engine, slug: str, actor: str, op: str, body: dict, now: datetime) -> dict:
    """An organiser action. `op`: rename | adjust | void-game | settle-game | invite | status | remove-entry |
    snapshot | snapshot-restore. Each is logged with who did it."""
    c = contest_or_404(engine, slug)
    cid = c["id"]
    extra: dict = {}
    try:
        if op == "rename":
            name = _wrap(store.admin_rename, engine, int(body["entryId"]), str(body["displayName"]))
            detail = {"entry": int(body["entryId"]), "name": name}
        elif op == "adjust":
            bal = _wrap(store.adjust, engine, int(body["entryId"]), int(body["cents"]), str(body.get("note") or ""), now)
            detail = {"entry": int(body["entryId"]), "cents": int(body["cents"]), "note": str(body.get("note")), "balance": bal}
        elif op == "void-game":
            settled = _wrap(store.void_game, engine, int(body["gameId"]), now)
            detail = {"game": int(body["gameId"]), "bets_settled": len(settled)}
        elif op == "settle-game":
            settled = _wrap(store.settle_game, engine, int(body["gameId"]), int(body["homeScore"]), int(body["awayScore"]), now)
            detail = {"game": int(body["gameId"]), "home": int(body["homeScore"]), "away": int(body["awayScore"]), "bets_settled": len(settled)}
        elif op == "invite":
            code = str(body["code"]).strip()
            if not code:
                raise RequestError(400, "BAD_REQUEST", "an invite needs a code")
            store.create_invite(engine, cid, code, int(body.get("maxUses", 1)), now)
            detail = {"code": code, "max_uses": int(body.get("maxUses", 1))}
        elif op == "rules":
            sw = {k: v for k, v in body.items() if k != "note"}
            _wrap(store.set_rule_switches, engine, cid, sw)
            detail = {"switches": sw}
        elif op == "status":
            _wrap(store.set_status, engine, cid, str(body["status"]))
            detail = {"status": str(body["status"])}
        elif op == "remove-entry":
            res = _wrap(store.remove_entry, engine, cid, int(body["entryId"]), str(body.get("inviteCode") or ""), now)
            detail = {"entry": res["entry_id"], "user": res["user_id"], "name": res["display_name"], "invite_restored": res["invite_restored"]}
        elif op == "snapshot":
            snap = _wrap(snapshots.take_snapshot, engine, cid, str(body.get("label") or ""), now, actor)
            detail = {"snapshot_id": snap["snapshot_id"], "label": snap["label"], "counts": snap["counts"]}
            extra = {"snapshot": snap}
        elif op == "snapshot-restore":
            rep = _wrap(snapshots.restore_snapshot, engine, cid, str(body["snapshotId"]), now, actor)
            detail = {"snapshot_id": rep["snapshot_id"], "pre_restore_snapshot_id": rep["pre_restore_snapshot_id"],
                      "partial": rep["partial"], "not_restored": rep["not_restored"], "sections": rep["sections"]}
            extra = {"restore": rep}
        else:
            raise RequestError(404, "NO_ROUTE", f"no organiser action {op!r}")
    except (KeyError, TypeError, ValueError) as e:
        raise RequestError(400, "BAD_REQUEST", f"bad request: {e}") from e
    except sa_exc.IntegrityError as e:
        raise RequestError(409, "DUPLICATE", "that already exists") from e
    store.log_admin(engine, cid, actor, op, detail, now)
    return {**_admin_state(engine, slug), **extra}

