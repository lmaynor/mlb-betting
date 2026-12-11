#!/usr/bin/env python3
"""Babysit ONE live position: 63x LAC YES (KXNFLGAME-26NOV29NELAC-LAC).

Authorized actions: read-only Kalshi reads + exactly one kind of order --
the SELL of this position when the paper layer emits its closing SELL
signal for NELAC (backfill=false). If the game goes final first, compute
settlement P&L and stop. Never buys. Never touches any other ticker.
"""
import json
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
LOG = f"{BASE}/live/babysit_nelac.log"

REPO_PATH = "/home/hatch/workspace/mlb-betting-combined"
GCLOUD = "/home/hatch/google-cloud-sdk/bin/gcloud"
GCP_PROJECT = "concrete-crow-445205-m4"

TICKER = "KXNFLGAME-26NOV29NELAC-LAC"
GAME = "NELAC"
CONTRACTS = 63
ENTRY_PRICE = 0.36
ENTRY_FEE = 1.0161
ENTRY_ORDER_ID = "01a22927-9288-7063-8d6f-4e0cf70a3786"
ENTRY_COST = CONTRACTS * ENTRY_PRICE + ENTRY_FEE  # 23.6961

HARD_STOP = datetime(2026, 11, 30, 2, 0, 0, tzinfo=timezone.utc)
POLL_S = 20


def log(msg):
    line = f"[{datetime.now(timezone.utc).isoformat()}] {msg}"
    print(line, flush=True)
    with open(LOG, "a") as f:
        f.write(line + "\n")


def append_trade(rec):
    rec["recorded_at_utc"] = datetime.now(timezone.utc).isoformat()
    with open(TRADES_LOG, "a") as f:
        f.write(json.dumps(rec) + "\n")
    log(f"trade record appended: {json.dumps(rec)[:400]}")


_client = None


def get_client():
    global _client
    if _client is not None:
        return _client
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
    _client = KalshiClient(PROD_QUOTES_ENV, key_id, pem)
    return _client


def position_contracts(client):
    """Current YES contracts held on TICKER per Kalshi (0 if none)."""
    for p in client.market_positions():
        if p.get("ticker") == TICKER:
            raw = p.get("position")
            try:
                return float(raw)
            except (TypeError, ValueError):
                return 0.0
    return 0.0


def read_new_signal_lines(state):
    """Return list of parsed signal dicts appended since last check."""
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


def game_final_and_score():
    """(is_final, home_score, away_score) for NELAC from runner state,
    falling back to the ESPN scoreboard tail."""
    try:
        st = json.load(open(RUNNER_STATE))
        g = st["games"][GAME]
        sb = g.get("sb") or {}
        if g.get("final"):
            return True, sb.get("hs"), sb.get("as")
    except Exception as e:
        log(f"runner_state read issue: {e}")
    try:
        with open(SCOREBOARD, "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            f.seek(max(0, size - 262144))
            tail = f.read().decode("utf-8", "replace")
        last = None
        for ln in tail.splitlines():
            if f'"code": "{GAME}"' in ln:
                try:
                    last = json.loads(ln)
                except json.JSONDecodeError:
                    pass
        if last and last.get("state") == "post":
            return True, last.get("hs"), last.get("as")
    except Exception as e:
        log(f"scoreboard read issue: {e}")
    return False, None, None


def execute_sell(trigger):
    """Sell all 63 contracts at best YES bid, IOC. Returns a result dict."""
    client = get_client()
    errors = 0
    sold_total = 0.0
    proceeds = 0.0
    fees = 0.0
    orders = []
    fills_all = []

    remaining = float(CONTRACTS)
    attempts = 0
    while remaining > 0 and attempts < 2:
        attempts += 1
        try:
            book = client.get_orderbook(TICKER)
            bid = book.best_bid("yes")
        except Exception as e:
            errors += 1
            log(f"client error #{errors} reading book: {e}")
            if errors >= 2:
                return {"status": "FAILED", "reason": f"client errors: {e}",
                        "sold": sold_total}
            time.sleep(3)
            continue
        if bid is None:
            log("no YES bid on book; cannot sell this attempt")
            return {"status": "FAILED", "reason": "no YES bid on book",
                    "sold": sold_total}
        coid = uuid.uuid4().hex
        try:
            resp = client.create_order(
                ticker=TICKER, client_order_id=coid, book_side="ask",
                count=remaining, price=bid,
                time_in_force="immediate_or_cancel", exchange_index=0)
            errors = 0
        except Exception as e:
            errors += 1
            log(f"client error #{errors} placing sell: {e}")
            if errors >= 2:
                return {"status": "FAILED", "reason": f"client errors: {e}",
                        "sold": sold_total, "orders": orders}
            time.sleep(3)
            continue
        orders.append({"client_order_id": coid, "count": remaining,
                       "price": bid, "response": resp})
        log(f"sell order placed: count={remaining} @ bid={bid} resp={json.dumps(resp)[:300]}")
        time.sleep(2.5)  # read-after-write lag
        order_id = (resp.get("order") or {}).get("order_id") or resp.get("order_id")
        try:
            fills = client.get_fills(ticker=TICKER, order_id=order_id) if order_id \
                else client.get_fills(ticker=TICKER)
            held = position_contracts(client)
        except Exception as e:
            errors += 1
            log(f"client error #{errors} verifying fills/position: {e}")
            if errors >= 2:
                return {"status": "FAILED", "reason": f"client errors: {e}",
                        "sold": sold_total, "orders": orders}
            fills, held = [], None
        for fl in fills:
            try:
                cnt = float(fl.get("count") or 0)
                px = float(fl.get("yes_price") or fl.get("price") or 0)
                fee = float(fl.get("fee_cost") or 0)
            except (TypeError, ValueError):
                continue
            fills_all.append(fl)
            sold_total += cnt
            proceeds += cnt * px
            fees += fee
        if held is not None:
            remaining = float(held)
            log(f"after attempt {attempts}: held={held}, sold_total={sold_total}")
        else:
            remaining = float(CONTRACTS) - sold_total
        if remaining <= 0:
            break

    pnl = proceeds - fees - ENTRY_COST
    status = "SOLD" if remaining <= 0 else "PARTIAL"
    return {"status": status, "sold": sold_total, "remaining": remaining,
            "gross_proceeds": round(proceeds, 4), "exit_fees": round(fees, 4),
            "entry_cost": ENTRY_COST, "realized_pnl": round(pnl, 4),
            "orders": orders, "fills": fills_all}


def settlement(final_hs, final_as):
    """Compute settlement P&L; try to read any settlement fee from Kalshi."""
    fee = 0.0
    settle_rec = None
    try:
        client = get_client()
        for s in client.get_settlements():
            if s.get("ticker") == TICKER:
                settle_rec = s
                fee = float(s.get("fee_cost") or s.get("settlement_fee") or 0)
                break
    except Exception as e:
        log(f"settlement read issue (fee assumed 0): {e}")
    try:
        hs, as_ = int(final_hs), int(final_as)
    except (TypeError, ValueError):
        hs = as_ = None
    if hs is not None and hs > as_:
        pnl = CONTRACTS * (1.00 - ENTRY_PRICE) - ENTRY_FEE - fee
        outcome = "WIN (LAC)"
    elif hs is not None and hs < as_:
        pnl = -(CONTRACTS * ENTRY_PRICE) - ENTRY_FEE - fee
        outcome = "LOSS (LAC)"
    else:
        pnl = None
        outcome = f"UNKNOWN final score hs={final_hs} as={final_as}"
    return {"status": "SETTLED", "outcome": outcome, "final_score_home_LAC": final_hs,
            "final_score_away_NE": final_as, "settlement_fee": fee,
            "settlement_record": settle_rec, "entry_cost": ENTRY_COST,
            "realized_pnl": (round(pnl, 4) if pnl is not None else None)}


def main():
    state = {"sig_lines": 0}
    # Baseline: everything already in the file is history, not a trigger.
    try:
        with open(SIGNALS) as f:
            state["sig_lines"] = sum(1 for _ in f)
    except FileNotFoundError:
        pass
    log(f"babysitter started; baseline signal lines={state['sig_lines']}; "
        f"watching for NELAC SELL (backfill=false) or game final")

    while datetime.now(timezone.utc) < HARD_STOP:
        final, hs, as_ = game_final_and_score()
        if final:
            log(f"game final detected (LAC {hs} - NE {as_}); settlement path")
            rec = {"kind": "settlement", "ticker": TICKER, "game": GAME,
                   "contracts": CONTRACTS, "entry_price": ENTRY_PRICE,
                   "entry_fee": ENTRY_FEE, "entry_order_id": ENTRY_ORDER_ID}
            rec.update(settlement(hs, as_))
            append_trade(rec)
            log(f"DONE settlement: {json.dumps(rec)[:400]}")
            return 0
        new = read_new_signal_lines(state)
        trigger = None
        for s in new:
            if (s.get("game") == GAME and s.get("action") == "SELL"
                    and s.get("backfill") is False):
                trigger = s
                break
        if trigger is not None:
            log(f"SELL trigger: {json.dumps(trigger)[:300]}")
            res = execute_sell(trigger)
            rec = {"kind": "sell_exit", "ticker": TICKER, "game": GAME,
                   "contracts": CONTRACTS, "entry_price": ENTRY_PRICE,
                   "entry_fee": ENTRY_FEE, "entry_order_id": ENTRY_ORDER_ID,
                   "trigger_signal": trigger}
            rec.update(res)
            append_trade(rec)
            log(f"DONE sell: status={res.get('status')} pnl={res.get('realized_pnl')}")
            return 0
        time.sleep(POLL_S)

    log("hard stop reached without trigger or final")
    append_trade({"kind": "hard_stop", "ticker": TICKER, "game": GAME,
                  "status": "NO_TRIGGER_BY_HARD_STOP"})
    return 1


if __name__ == "__main__":
    sys.exit(main())
