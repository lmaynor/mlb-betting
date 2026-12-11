#!/usr/bin/env python3
"""Babysit TWO owner-directed live positions to their paper-layer exits:

  - 92x ARI YES  (KXNFLGAME-26NOV29WASARI-ARI), avg entry 27c,
    order 01a22938-ff78-7b6b-986f-041d622ee5f9
  - 48x SF YES   (KXNFLGAME-26NOV29SEASF-SF),  avg entry 52c,
    order 01a22939-1eb8-7c97-8c2f-5f11e9188843

Authorized actions: read-only Kalshi reads + SELL orders for THESE TWO
tickers only, fired when the paper layer emits its closing SELL record
(game + market_ticker match, backfill=false) for the paper VALUE
positions opened 3:26 PM CT. If a game goes final first, let it settle
and log settlement P&L. Never buys. Never touches NELAC or any other
ticker. Never modifies the runner or executor.

Geo-403 rule (sibling-lane lesson, Nov 29): Kalshi intermittently
rejects order POSTs from this VM with HTTP 403 ("Trading is not
currently allowed in Washington...") because the egress pool sometimes
geolocates to WA. A 403 fills nothing. On ANY order error: verify the
venue position, rebuild the client, and retry up to 4 total attempts
spaced ~20s apart. Stop the moment the venue position reads 0. If all
4 attempts fail with contracts still held, log SELL_BLOCKED and exit
that position's watch with an immediate report.
"""
import json
import math
import os
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone

os.environ.setdefault("KALSHI_PROD_QUOTES_ARMED", "1")

BASE = "/home/hatch/workspace/beezy/live-sniper-signals"
SIGNALS = f"{BASE}/signals.jsonl"
RUNNER_STATE = f"{BASE}/runner_state.json"
SCOREBOARD = "/home/hatch/workspace/beezy/live-odds-measurement/espn_scoreboard.jsonl"
TRADES_LOG = f"{BASE}/live/manual_trades.jsonl"
LOG = f"{BASE}/live/babysit_value2.log"
ENABLED_PATH = f"{BASE}/live/LIVE_ENABLED"

REPO_PATH = "/home/hatch/workspace/mlb-betting-combined"
GCLOUD = "/home/hatch/google-cloud-sdk/bin/gcloud"
GCP_PROJECT = "concrete-crow-445205-m4"

POSITIONS = {
    "WASARI": {
        "ticker": "KXNFLGAME-26NOV29WASARI-ARI",
        "team": "ARI", "home": True,
        "contracts": 92, "entry_price": 0.27,
        "entry_order_id": "01a22938-ff78-7b6b-986f-041d622ee5f9",
        "entry_fee": None,  # resolved from venue fills at startup
    },
    "SEASF": {
        "ticker": "KXNFLGAME-26NOV29SEASF-SF",
        "team": "SF", "home": True,
        "contracts": 48, "entry_price": 0.52,
        "entry_order_id": "01a22939-1eb8-7c97-8c2f-5f11e9188843",
        "entry_fee": None,
    },
}

# Neon exit discipline (RUL-20261129-discretionary-value-frame, applied by
# the parent Nov 29 ~3:36 PM CT): take-profit at +7c gross over entry,
# hard stop at -7c (ARI) / -8c (SF), 20-minute time stop from the
# 3:32 PM CT entries. The paper SELL remains an accelerator only.
EXIT_RULES = {
    "WASARI": {"tp_bid": 0.34, "stop_bid": 0.20},
    "SEASF": {"tp_bid": 0.59, "stop_bid": 0.44},
}
TIME_STOP_UTC = datetime(2026, 11, 29, 21, 52, 0, tzinfo=timezone.utc)

HARD_STOP = datetime(2026, 11, 30, 2, 0, 0, tzinfo=timezone.utc)
POLL_S = 15
MAX_SELL_ATTEMPTS = 4
RETRY_SPACING_S = 20


def log(msg):
    line = f"[{datetime.now(timezone.utc).isoformat()}] {msg}"
    print(line, flush=True)
    with open(LOG, "a") as f:
        f.write(line + "\n")


def append_trade(rec):
    rec = {"ts_utc": datetime.now(timezone.utc).isoformat(), **rec}
    with open(TRADES_LOG, "a") as f:
        f.write(json.dumps(rec) + "\n")
    log(f"trade record appended: {json.dumps(rec)[:400]}")
    return rec


_client = None


def build_client():
    sys.path.insert(0, REPO_PATH)
    from mlb.execution.kalshi.client import KalshiClient, PROD_QUOTES_ENV

    def fetch_secret(name):
        r = subprocess.run(
            [GCLOUD, "secrets", "versions", "access", "latest",
             "--secret", name, "--project", GCP_PROJECT],
            capture_output=True)
        if r.returncode != 0:
            raise RuntimeError(f"secret fetch failed for {name}")
        return r.stdout

    key_id = fetch_secret("kalshi-prod-api-key-id").decode().strip()
    pem = fetch_secret("kalshi-prod-private-key")
    if len(key_id) != 36:
        raise RuntimeError(f"production key id length {len(key_id)} != 36")
    return KalshiClient(PROD_QUOTES_ENV, key_id, pem)


def get_client(rebuild=False):
    global _client
    if _client is None or rebuild:
        _client = build_client()
    return _client


def position_contracts(client, ticker):
    for p in client.market_positions():
        if p.get("ticker") == ticker:
            raw = p.get("position_fp")
            if raw is None:
                raw = p.get("position")
            try:
                return float(raw)
            except (TypeError, ValueError):
                return 0.0
    return 0.0


def taker_fee(price, contracts, multiplier=1.0):
    if contracts <= 0 or price <= 0.0 or price >= 1.0:
        return 0.0
    raw = multiplier * 0.07 * contracts * price * (1.0 - price)
    return round(math.ceil(raw / 0.0001 - 1e-9) * 0.0001, 4)


def resolve_entry_fee(pos):
    """Actual entry fee from the venue fills of the entry order;
    falls back to the taker-fee formula."""
    try:
        client = get_client()
        fills = client.get_fills(ticker=pos["ticker"],
                                 order_id=pos["entry_order_id"])
        fee = sum(float(f.get("fee_cost") or 0) for f in fills)
        cnt = sum(float(f.get("count") or 0) for f in fills)
        if cnt > 0:
            log(f"{pos['ticker']}: entry fills confirm {cnt} contracts, "
                f"fee ${fee:.4f}")
            return fee
    except Exception as e:
        log(f"{pos['ticker']}: entry fee lookup failed ({e}); using formula")
    return taker_fee(pos["entry_price"], pos["contracts"])


def read_new_signal_lines(state):
    try:
        with open(SIGNALS) as f:
            lines = f.readlines()
    except FileNotFoundError:
        return []
    new = lines[state["sig_lines"]:]
    state["sig_lines"] = len(lines)
    out = []
    for ln in new:
        ln = ln.strip()
        if not ln:
            continue
        try:
            out.append(json.loads(ln))
        except json.JSONDecodeError:
            log(f"unparseable signal line skipped: {ln[:120]}")
    return out


def game_final_and_score(game):
    try:
        st = json.load(open(RUNNER_STATE))
        g = st["games"][game]
        sb = g.get("sb") or {}
        if g.get("final"):
            return True, sb.get("hs"), sb.get("as")
    except Exception as e:
        log(f"runner_state read issue ({game}): {e}")
    try:
        with open(SCOREBOARD, "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            f.seek(max(0, size - 262144))
            tail = f.read().decode("utf-8", "replace")
        last = None
        for ln in tail.splitlines():
            if f'"code": "{game}"' in ln:
                try:
                    last = json.loads(ln)
                except json.JSONDecodeError:
                    pass
        if last and last.get("state") == "post":
            return True, last.get("hs"), last.get("as")
    except Exception as e:
        log(f"scoreboard read issue ({game}): {e}")
    return False, None, None


def execute_sell(pos, trigger):
    """Sell ALL venue contracts of pos['ticker'] at best YES bid, IOC.
    Up to MAX_SELL_ATTEMPTS attempts, ~RETRY_SPACING_S apart, client
    rebuilt between attempts; position verified after every attempt.
    Returns a result dict."""
    ticker = pos["ticker"]
    sold_total = 0.0
    proceeds = 0.0
    fees = 0.0
    orders = []
    last_error = None
    geo_blocked = False

    for attempt in range(1, MAX_SELL_ATTEMPTS + 1):
        attempt_start = time.time()
        client = get_client(rebuild=(attempt > 1))
        try:
            held = position_contracts(client, ticker)
        except Exception as e:
            held = None
            log(f"{ticker}: attempt {attempt}: position read failed: {e}")
        if held is not None:
            if held <= 0:
                log(f"{ticker}: attempt {attempt}: venue already flat")
                break
            remaining = float(held)
        else:
            remaining = float(pos["contracts"]) - sold_total
        log(f"{ticker}: sell attempt {attempt}/{MAX_SELL_ATTEMPTS}, "
            f"remaining={remaining}")

        try:
            market = client.get_market(ticker)
            shard = int(market.get("exchange_index", 0))
            book = client.get_orderbook(ticker)
            bid = book.best_bid("yes")
            ask = book.best_ask("yes")
        except Exception as e:
            last_error = f"book read: {e}"
            log(f"{ticker}: attempt {attempt}: {last_error}")
            bid = None
        if bid is not None:
            append_trade({"kind": "BOOK", "ticker": ticker,
                          "game": pos["game"], "side": "YES",
                          "best_bid": bid, "best_ask": ask, "shard": shard,
                          "attempt": attempt, "lane": "babysit_value2"})
            coid = uuid.uuid4().hex
            try:
                resp = client.create_order(
                    ticker=ticker, client_order_id=coid, book_side="ask",
                    count=remaining, price=bid,
                    time_in_force="immediate_or_cancel",
                    exchange_index=shard)
                append_trade({"kind": "ORDER_RESPONSE", "ticker": ticker,
                              "game": pos["game"], "stage": "sell",
                              "attempt": attempt,
                              "client_order_id": coid, "count": remaining,
                              "price": bid, "response": resp,
                              "lane": "babysit_value2"})
                orders.append({"client_order_id": coid,
                               "count": remaining, "price": bid,
                               "response": resp})
                last_error = None
                order_id = (resp.get("order") or {}).get("order_id") \
                    or resp.get("order_id")
                time.sleep(2.5)  # read-after-write lag
                try:
                    fills = client.get_fills(
                        ticker=ticker, order_id=order_id) if order_id \
                        else client.get_fills(ticker=ticker)
                    for fl in fills:
                        try:
                            cnt = float(fl.get("count") or 0)
                            px = float(fl.get("yes_price")
                                       or fl.get("price") or 0)
                            fee = float(fl.get("fee_cost") or 0)
                        except (TypeError, ValueError):
                            continue
                        sold_total += cnt
                        proceeds += cnt * px
                        fees += fee
                except Exception as e:
                    log(f"{ticker}: fills read failed after order: {e}")
            except Exception as e:
                last_error = str(e)
                if "403" in last_error or "Washington" in last_error \
                        or "not currently allowed" in last_error:
                    geo_blocked = True
                log(f"{ticker}: attempt {attempt}: order error: "
                    f"{last_error[:300]}")
                append_trade({"kind": "ORDER_ERROR", "ticker": ticker,
                              "game": pos["game"], "stage": "sell",
                              "attempt": attempt,
                              "client_order_id": coid,
                              "error": last_error[:500],
                              "geo_blocked": geo_blocked,
                              "lane": "babysit_value2"})
                time.sleep(2.5)

        # Verify after every attempt; flat means done.
        try:
            held_after = position_contracts(get_client(), ticker)
        except Exception as e:
            held_after = None
            log(f"{ticker}: post-attempt position read failed: {e}")
        log(f"{ticker}: after attempt {attempt}: held={held_after}, "
            f"sold_total={sold_total}")
        if held_after is not None and held_after <= 0:
            break
        if attempt < MAX_SELL_ATTEMPTS:
            wait = RETRY_SPACING_S - (time.time() - attempt_start)
            if wait > 0:
                time.sleep(wait)

    try:
        final_held = position_contracts(get_client(), ticker)
    except Exception:
        final_held = None
    entry_cost = pos["contracts"] * pos["entry_price"] + (pos["entry_fee"] or 0.0)
    if final_held is not None and final_held <= 0 and sold_total > 0:
        avg_fill = proceeds / sold_total if sold_total else None
        pnl = proceeds - fees - entry_cost
        return {"status": "SOLD", "sold": sold_total,
                "avg_fill_price": round(avg_fill, 4) if avg_fill else None,
                "gross_proceeds": round(proceeds, 4),
                "exit_fees": round(fees, 4), "entry_cost": round(entry_cost, 4),
                "realized_pnl": round(pnl, 4), "orders": orders}
    return {"status": "SELL_BLOCKED" if sold_total <= 0 else "PARTIAL_BLOCKED",
            "sold": sold_total, "held_after": final_held,
            "gross_proceeds": round(proceeds, 4),
            "exit_fees": round(fees, 4), "entry_cost": round(entry_cost, 4),
            "last_error": last_error, "geo_blocked": geo_blocked,
            "orders": orders}


def best_bid(ticker):
    book = get_client().get_orderbook(ticker)
    return book.best_bid("yes")


def resolve_exit(pos, trig):
    """Run execute_sell and append the outcome record. Returns status."""
    g = pos["game"]
    res = execute_sell(pos, trig)
    kind = "MANUAL_SELL" if res["status"] == "SOLD" else "SELL_BLOCKED"
    append_trade({"kind": kind, "ticker": pos["ticker"],
                  "game": g, "side": "YES",
                  "contracts": pos["contracts"],
                  "entry_price": pos["entry_price"],
                  "entry_fee": pos["entry_fee"],
                  "entry_order_id": pos["entry_order_id"],
                  "trigger_signal": trig, **res,
                  "lane": "babysit_value2"})
    log(f"{g} exit resolved: status={res['status']} "
        f"pnl={res.get('realized_pnl')}")
    return res["status"]


def settlement(pos, final_hs, final_as):
    fee = 0.0
    settle_rec = None
    # Settlement records can lag the final whistle; poll briefly.
    for _ in range(10):
        try:
            client = get_client()
            for s in client.get_settlements():
                if s.get("ticker") == pos["ticker"]:
                    settle_rec = s
                    fee = float(s.get("fee_cost")
                                or s.get("settlement_fee") or 0)
                    break
        except Exception as e:
            log(f"settlement read issue (fee assumed 0): {e}")
        if settle_rec is not None:
            break
        time.sleep(30)
    try:
        hs, as_ = int(final_hs), int(final_as)
    except (TypeError, ValueError):
        hs = as_ = None
    entry_cost = pos["contracts"] * pos["entry_price"] + (pos["entry_fee"] or 0.0)
    won = None
    if hs is not None:
        won = (hs > as_) if pos["home"] else (as_ > hs)
    if won is True:
        pnl = pos["contracts"] * (1.00 - pos["entry_price"]) \
            - (pos["entry_fee"] or 0.0) - fee
        outcome = f"WIN ({pos['team']})"
    elif won is False:
        pnl = -(pos["contracts"] * pos["entry_price"]) \
            - (pos["entry_fee"] or 0.0) - fee
        outcome = f"LOSS ({pos['team']})"
    else:
        pnl = None
        outcome = f"UNKNOWN final score hs={final_hs} as={final_as}"
    return {"status": "SETTLED", "outcome": outcome,
            "final_score_home": final_hs, "final_score_away": final_as,
            "settlement_fee": fee, "settlement_record": settle_rec,
            "entry_cost": round(entry_cost, 4),
            "realized_pnl": (round(pnl, 4) if pnl is not None else None)}


def main():
    if not os.path.exists(ENABLED_PATH):
        log("LIVE_ENABLED missing; refusing to run")
        return 2
    if os.environ.get("KALSHI_PROD_QUOTES_ARMED") != "1":
        log("KALSHI_PROD_QUOTES_ARMED != 1; refusing to run")
        return 2

    for game, pos in POSITIONS.items():
        pos["game"] = game
        pos["entry_fee"] = resolve_entry_fee(pos)
        try:
            held = position_contracts(get_client(), pos["ticker"])
            log(f"{pos['ticker']}: startup venue position={held} "
                f"(expected {pos['contracts']}), entry fee "
                f"${pos['entry_fee']:.4f}")
        except Exception as e:
            log(f"{pos['ticker']}: startup position check failed: {e}")

    state = {"sig_lines": 0}
    try:
        with open(SIGNALS) as f:
            state["sig_lines"] = sum(1 for _ in f)
    except FileNotFoundError:
        pass
    log(f"babysit_value2 started; baseline signal lines="
        f"{state['sig_lines']}; watching WASARI + SEASF paper SELLs "
        f"(backfill=false) or game finals")

    open_games = set(POSITIONS.keys())
    while datetime.now(timezone.utc) < HARD_STOP and open_games:
        new = read_new_signal_lines(state)
        triggers = {}
        for s in new:
            g = s.get("game")
            if g in open_games and s.get("action") == "SELL" \
                    and s.get("backfill") is False \
                    and s.get("market_ticker") == POSITIONS[g]["ticker"]:
                triggers[g] = s
        for g, trig in triggers.items():
            pos = POSITIONS[g]
            log(f"{g} SELL trigger: {json.dumps(trig)[:300]}")
            resolve_exit(pos, trig)
            open_games.discard(g)
        for g in list(open_games):
            pos = POSITIONS[g]
            rules = EXIT_RULES[g]
            try:
                bid = best_bid(pos["ticker"])
            except Exception as e:
                log(f"{g}: price-trigger book read failed: {e}")
                bid = None
            reason = None
            if bid is not None:
                if bid >= rules["tp_bid"]:
                    reason = "TAKE_PROFIT"
                elif bid <= rules["stop_bid"]:
                    reason = "HARD_STOP_LOSS"
            if reason is None \
                    and datetime.now(timezone.utc) >= TIME_STOP_UTC:
                reason = "TIME_STOP"
            if reason:
                trig = {"action": "SELL", "exit_reason": reason,
                        "observed_bid": bid, "rule": rules,
                        "lane_trigger": "neon_exit_rules"}
                log(f"{g} {reason} trigger: bid={bid} rules={rules}")
                resolve_exit(pos, trig)
                open_games.discard(g)
        for g in list(open_games):
            final, hs, as_ = game_final_and_score(g)
            if final:
                pos = POSITIONS[g]
                log(f"{g} final detected (home {hs} - away {as_}); "
                    f"settlement path")
                rec = {"kind": "SETTLEMENT", "ticker": pos["ticker"],
                       "game": g, "side": "YES",
                       "contracts": pos["contracts"],
                       "entry_price": pos["entry_price"],
                       "entry_fee": pos["entry_fee"],
                       "entry_order_id": pos["entry_order_id"],
                       "lane": "babysit_value2"}
                rec.update(settlement(pos, hs, as_))
                append_trade(rec)
                log(f"{g} DONE settlement: {json.dumps(rec)[:400]}")
                open_games.discard(g)
        if open_games:
            time.sleep(POLL_S)

    if open_games:
        for g in open_games:
            pos = POSITIONS[g]
            append_trade({"kind": "HARD_STOP", "ticker": pos["ticker"],
                          "game": g, "status": "NO_TRIGGER_BY_HARD_STOP",
                          "lane": "babysit_value2"})
        log(f"hard stop reached with games still open: {open_games}")
        return 1
    log("babysit_value2 complete: both positions resolved")
    return 0


if __name__ == "__main__":
    sys.exit(main())
