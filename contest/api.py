"""Flask routes for the Bankroll Challenge. A thin layer: authenticate, parse, call `contest.service`, serialise.

    GET  /api/contest/<slug>/feed?name=<suggested>     the page's whole state for the signed-in player
    POST /api/contest/<slug>/place | join | rename | cashout     each returns the fresh feed
    POST /api/contest/bridge/mint | exchange | validate | revoke | revoke-user  sign-in bridge codes and sessions
    POST /contest-refresh                              scheduler: fetch ESPN, update the board, grade finals (body: {slug, include?})

Auth: the Next server calls these with the site API key (X-API-Key) and the Clerk user id it already verified (X-Contest-User). The
browser never reaches this service. The whole surface is OFF unless CONTEST_ENABLED is on (0 / false / off / no / empty all mean off)
and answers 404 when it is. The clock is the server's: no request body can set `now`.
"""
from __future__ import annotations

import logging
import os
from datetime import datetime, timezone

from flask import Blueprint, jsonify, request

from contest import chat, notify, refresh as refresh_mod, service, store
from contest.ratelimit import RateLimiter
from contest.schema import ensure_schema

logger = logging.getLogger(__name__)
_OFF = {"", "0", "false", "off", "no"}
_ACTIONS = {"place": service.place, "join": service.join, "rename": service.rename, "cashout": service.cash_out}


def contest_enabled(env=os.environ) -> bool:
    return (env.get("CONTEST_ENABLED") or "").strip().lower() not in _OFF


def register_contest_api(app, get_engine, auth_required, scheduler_auth_required, limiter: RateLimiter | None = None) -> None:
    """Attach the routes. `get_engine` -> SQLAlchemy engine; the two auth callables return None when allowed, else a Flask response."""
    bp = Blueprint("contest", __name__)                            # built per call so a test can register it on many apps
    state = {"schema": False}
    limiter = limiter or RateLimiter()

    def limited(bucket):
        wait = limiter.check(user_id(), bucket)
        if not wait:
            return None
        resp = jsonify({"error": {"code": "RATE_LIMITED", "message": f"Too many requests. Try again in {int(wait) + 1} seconds.", "detail": {"retry_after": int(wait) + 1}}})
        return resp, 429, {"Retry-After": str(int(wait) + 1)}

    def public_limited(bucket):
        key = (request.headers.get("X-Forwarded-For") or request.remote_addr or "public").split(",")[0].strip()
        wait = limiter.check(f"pub:{key}", bucket)
        if not wait:
            return None
        resp = jsonify({"error": {"code": "RATE_LIMITED", "message": f"Too many requests. Try again in {int(wait) + 1} seconds.", "detail": {"retry_after": int(wait) + 1}}})
        return resp, 429, {"Retry-After": str(int(wait) + 1)}

    def engine():
        e = get_engine()
        if not state["schema"]:
            ensure_schema(e)                                       # idempotent; first request creates the tables
            state["schema"] = True
        return e

    def gate():
        if not contest_enabled():
            return jsonify({"error": {"code": "OFF", "message": "the contest is not enabled"}}), 404
        return auth_required(request)

    def user_id():
        return (request.headers.get("X-Contest-User") or "").strip()

    def run(fn, *args):
        try:
            return jsonify(fn(*args))
        except service.RequestError as e:
            return jsonify(e.body()), e.http
        except Exception:                                          # noqa: BLE001
            logger.exception("contest request failed")
            return jsonify({"error": {"code": "SERVER", "message": "something went wrong"}}), 500

    @bp.route("/api/contest/<slug>/board", methods=["GET"])
    def board_route(slug):
        err = gate()
        if err:
            return err
        slow = public_limited("read")
        if slow:
            return slow
        return run(lambda: service.board(engine(), slug, datetime.now(timezone.utc)))

    @bp.route("/api/contest/<slug>/invite-check", methods=["POST"])
    def invite_check_route(slug):
        err = gate()
        if err:
            return err
        slow = public_limited("join")
        if slow:
            return slow
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify({"error": {"code": "BAD_REQUEST", "message": "a JSON object body is required"}}), 400
        return run(lambda: service.invite_check(engine(), slug, str(body.get("code") or "")))

    # Trust rule: userId arrives in the body and is trusted ONLY because gate() has already required the site API key; no other caller can mint.
    @bp.route("/api/contest/bridge/mint", methods=["POST"])
    def bridge_mint_route():
        err = gate()
        if err:
            return err
        slow = public_limited("bridge_mint")
        if slow:
            return slow
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify({"error": {"code": "BAD_REQUEST", "message": "a JSON object body is required"}}), 400
        return run(lambda: service.bridge_mint(engine(), body, datetime.now(timezone.utc)))

    @bp.route("/api/contest/bridge/exchange", methods=["POST"])
    def bridge_exchange_route():
        err = gate()
        if err:
            return err
        slow = public_limited("bridge_exchange")
        if slow:
            return slow
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify({"error": {"code": "BAD_REQUEST", "message": "a JSON object body is required"}}), 400
        return run(lambda: service.bridge_exchange(engine(), body, datetime.now(timezone.utc)))

    @bp.route("/api/contest/bridge/validate", methods=["POST"])
    def bridge_validate_route():
        err = gate()
        if err:
            return err
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify({"error": {"code": "BAD_REQUEST", "message": "a JSON object body is required"}}), 400
        return run(lambda: service.bridge_validate(engine(), body, datetime.now(timezone.utc)))

    @bp.route("/api/contest/bridge/revoke", methods=["POST"])
    def bridge_revoke_route():
        err = gate()
        if err:
            return err
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify({"error": {"code": "BAD_REQUEST", "message": "a JSON object body is required"}}), 400
        return run(lambda: service.bridge_revoke(engine(), body, datetime.now(timezone.utc)))

    @bp.route("/api/contest/bridge/revoke-user", methods=["POST"])
    def bridge_revoke_user_route():
        err = gate()
        if err:
            return err
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify({"error": {"code": "BAD_REQUEST", "message": "a JSON object body is required"}}), 400
        return run(lambda: service.bridge_revoke_user(engine(), body, datetime.now(timezone.utc)))

    @bp.route("/api/contest/<slug>/feed", methods=["GET"])
    def feed_route(slug):
        err = gate()
        if err:
            return err
        if not user_id():
            return jsonify({"error": {"code": "NO_USER", "message": "sign in first"}}), 401
        slow = limited("read")
        if slow:
            return slow
        return run(lambda: service.feed(engine(), slug, user_id(), datetime.now(timezone.utc), (request.args.get("name") or "")[:40]))

    @bp.route("/api/contest/<slug>/<action>", methods=["POST"])
    def action_route(slug, action):
        err = gate()
        if err:
            return err
        fn = _ACTIONS.get(action)
        if fn is None:
            return jsonify({"error": {"code": "NO_ROUTE", "message": f"no action {action!r}"}}), 404
        if not user_id():
            return jsonify({"error": {"code": "NO_USER", "message": "sign in first"}}), 401
        slow = limited(action)
        if slow:
            return slow
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify({"error": {"code": "BAD_REQUEST", "message": "a JSON object body is required"}}), 400
        return run(lambda: fn(engine(), slug, user_id(), body, datetime.now(timezone.utc)))

    def admin_gate():
        err = gate()
        if err:
            return err
        if not user_id():
            return jsonify({"error": {"code": "NO_USER", "message": "sign in first"}}), 401
        # the Next proxy sets this only after checking the player's Clerk organiser role; the site key is what makes the header trustworthy
        if request.headers.get("X-Contest-Admin") != "1":
            return jsonify({"error": {"code": "FORBIDDEN", "message": "organisers only"}}), 403
        return None

    @bp.route("/api/contest/<slug>/admin", methods=["GET"])
    def admin_state_route(slug):
        err = admin_gate()
        if err:
            return err
        return run(lambda: service.admin_state(engine(), slug))

    @bp.route("/api/contest/<slug>/admin/<op>", methods=["POST"])
    def admin_op_route(slug, op):
        err = admin_gate()
        if err:
            return err
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify({"error": {"code": "BAD_REQUEST", "message": "a JSON object body is required"}}), 400
        return run(lambda: service.admin_action(engine(), slug, user_id(), op, body, datetime.now(timezone.utc)))

    def chat_gate(slug):
        err = gate()
        if err:
            return None, err
        if not user_id():
            return None, (jsonify({"error": {"code": "NO_USER", "message": "sign in first"}}), 401)
        try:
            e = engine()
            c = service.contest_or_404(e, slug)
            chat.require_member(e, c["id"], user_id())
            return c, None
        except service.RequestError as exc:
            return None, (jsonify(exc.body()), exc.http)

    @bp.route("/api/contest/<slug>/chat/messages", methods=["GET"])
    def chat_list_route(slug):
        c, err = chat_gate(slug)
        if err:
            return err
        try:
            before_raw = request.args.get("before_id")
            after_raw = request.args.get("after_id")
            limit_raw = request.args.get("limit")
            before_id = int(before_raw) if before_raw not in (None, "") else None
            after_id = int(after_raw) if after_raw not in (None, "") else None
            limit = int(limit_raw) if limit_raw not in (None, "") else 50
        except ValueError:
            return jsonify({"error": {"code": "BAD_REQUEST", "message": "before_id, after_id, and limit must be integers"}}), 400
        updated_raw = request.args.get("updated_since")
        if updated_raw not in (None, ""):
            try:
                updated_since = chat.normalize_iso(updated_raw)
            except service.RequestError as exc:
                return jsonify(exc.body()), exc.http
            def _poll():
                res = chat.poll_messages(engine(), c, user_id(), after_id=after_id, updated_since=updated_since, limit=limit)
                res["first_unread_id"] = chat.first_unread_id(engine(), c, user_id())
                return res
            return run(_poll)
        return run(lambda: {
            "messages": chat.list_messages(engine(), c, user_id(), before_id=before_id, after_id=after_id, limit=limit),
            "changed": [],
            "server_time": store.iso(datetime.now(timezone.utc)),
            "first_unread_id": chat.first_unread_id(engine(), c, user_id()),
        })

    @bp.route("/api/contest/<slug>/chat/messages", methods=["POST"])
    def chat_post_route(slug):
        c, err = chat_gate(slug)
        if err:
            return err
        slow = limited("chat_post")
        if slow:
            return slow
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify({"error": {"code": "BAD_REQUEST", "message": "a JSON object body is required"}}), 400
        try:
            msg, created = chat.post_message(
                engine(), c, user_id(), body.get("body"), body.get("client_nonce"),
                datetime.now(timezone.utc), return_created=True,
            )
        except service.RequestError as exc:
            return jsonify(exc.body()), exc.http
        except Exception:                                          # noqa: BLE001
            logger.exception("contest chat post failed")
            return jsonify({"error": {"code": "SERVER", "message": "something went wrong"}}), 500
        return jsonify({"message": msg}), (201 if created else 200)

    @bp.route("/api/contest/<slug>/chat/messages/<int:message_id>", methods=["PATCH"])
    def chat_edit_route(slug, message_id):
        c, err = chat_gate(slug)
        if err:
            return err
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify({"error": {"code": "BAD_REQUEST", "message": "a JSON object body is required"}}), 400
        return run(lambda: {"message": chat.edit_message(engine(), c, user_id(), message_id, body.get("body"), datetime.now(timezone.utc))})

    @bp.route("/api/contest/<slug>/chat/messages/<int:message_id>", methods=["DELETE"])
    def chat_delete_route(slug, message_id):
        c, err = chat_gate(slug)
        if err:
            return err
        is_admin = request.headers.get("X-Contest-Admin") == "1"
        return run(lambda: chat.delete_message(engine(), c, user_id(), message_id, is_admin, datetime.now(timezone.utc)))

    @bp.route("/api/contest/<slug>/chat/messages/<int:message_id>/reactions", methods=["POST"])
    def chat_reaction_route(slug, message_id):
        c, err = chat_gate(slug)
        if err:
            return err
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify({"error": {"code": "BAD_REQUEST", "message": "a JSON object body is required"}}), 400
        return run(lambda: chat.toggle_reaction(engine(), c, user_id(), message_id, body.get("emoji"), datetime.now(timezone.utc)))

    @bp.route("/api/contest/<slug>/chat/read", methods=["POST"])
    def chat_read_route(slug):
        c, err = chat_gate(slug)
        if err:
            return err
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify({"error": {"code": "BAD_REQUEST", "message": "a JSON object body is required"}}), 400
        if "last_read_message_id" not in body:
            return jsonify({"error": {"code": "BAD_REQUEST", "message": "last_read_message_id is required"}}), 400
        return run(lambda: {"last_read_message_id": chat.mark_read(engine(), c, user_id(), body.get("last_read_message_id"), datetime.now(timezone.utc))})

    @bp.route("/contest-setup", methods=["POST"])
    def setup_route():
        if not contest_enabled():
            return jsonify({"error": {"code": "OFF", "message": "the contest is not enabled"}}), 404
        err = scheduler_auth_required(request)
        if err:
            return err
        body = request.get_json(silent=True) or {}
        slug, name = str(body.get("slug") or "").strip(), str(body.get("name") or "").strip()
        if not slug or not name:
            return jsonify({"error": {"code": "BAD_REQUEST", "message": "slug and name are required"}}), 400
        try:
            res = store.ensure_contest(engine(), slug, name, str(body.get("sport") or "ncaaf"), (str(body.get("invite_code") or "").strip() or None),
                                       int(body.get("invite_uses", 25)), datetime.now(timezone.utc))
        except store.ContestError as e:
            return jsonify({"error": {"code": e.code, "message": e.message}}), 400
        except Exception:                                          # noqa: BLE001
            logger.exception("contest setup failed")
            return jsonify({"error": {"code": "SERVER", "message": "setup failed"}}), 500
        return jsonify(res)

    @bp.route("/contest-refresh", methods=["POST"])
    def refresh_route():
        if not contest_enabled():
            return jsonify({"error": {"code": "OFF", "message": "the contest is not enabled"}}), 404
        err = scheduler_auth_required(request)
        if err:
            return err
        body = request.get_json(silent=True) or {}
        slug = str(body.get("slug") or "")
        if not slug:
            return jsonify({"error": {"code": "BAD_REQUEST", "message": "slug is required"}}), 400
        try:
            if body.get("halftime"):
                res = refresh_mod.halftime_refresh(engine(), slug, datetime.now(timezone.utc), include=body.get("include") or None)
            else:
                res = refresh_mod.refresh(engine(), slug, datetime.now(timezone.utc), include=body.get("include") or None,
                                          days_back=int(body.get("days_back", 2)), days_ahead=int(body.get("days_ahead", 14)))
                # Price passes, in supersession order (OPS-110): BestBook first (its quotes replace unconditionally),
                # then the ParlayAPI seed, which fills only markets BestBook does not carry. Each is guarded: a dead
                # price feed never fails the slate refresh, and each reports into the response like the ESPN pass.
                # A cadence-skipped refresh (OPS-216) skips the price passes with it: no odds pull on a held tick.
                # A guard-forced refresh (cadence scope "settlement") runs them not at all either: the settlement
                # guards force ESPN/state/settlement work only, never price pulls.
                if res.get("skipped"):
                    res["bestbook"] = {"skipped": "cadence"}
                    res["parlay_seed"] = {"skipped": "cadence"}
                    price_passes = ()
                elif (res.get("cadence") or {}).get("scope") == "settlement":
                    res["bestbook"] = {"skipped": "settlement_scope"}
                    res["parlay_seed"] = {"skipped": "settlement_scope"}
                    price_passes = ()
                else:
                    price_passes = (("bestbook", "contest.bestbook", "bestbook_refresh"),
                                    ("parlay_seed", "contest.parlayseed", "parlay_seed_refresh"))
                for name, mod, fn in price_passes:
                    try:
                        import importlib
                        res[name] = getattr(importlib.import_module(mod), fn)(engine(), slug, datetime.now(timezone.utc))
                    except Exception as exc:  # noqa: BLE001 - prices are a companion, never a reason to fail the refresh
                        logger.exception("contest %s pass failed", name)
                        res[name] = {"error": f"{type(exc).__name__}: {exc}"}
        except ValueError as e:
            return jsonify({"error": {"code": "NO_CONTEST", "message": str(e)}}), 404
        except Exception:                                          # noqa: BLE001
            logger.exception("contest refresh failed")
            return jsonify({"error": {"code": "SERVER", "message": "refresh failed"}}), 500
        if notify.enabled():
            try:
                hook = os.environ["CONTEST_DISCORD_WEBHOOK"].strip()
                res["notify"] = notify.notify_pass(engine(), store.contest_by_slug(engine(), slug)["id"], datetime.now(timezone.utc), lambda m: notify.post_discord(hook, m))
            except Exception:                                      # noqa: BLE001 - announcements are a courtesy, never a reason to fail the refresh
                logger.exception("contest notify failed")
        return jsonify(res)

    app.register_blueprint(bp)
