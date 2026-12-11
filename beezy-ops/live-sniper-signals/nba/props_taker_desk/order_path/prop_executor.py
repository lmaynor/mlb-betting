#!/usr/bin/env python3
"""KXNBAREB prop taker order path — main program (DARK by default).

Modes:
  dry (default): read a desk decisions file (JSONL), and for every
    FIRE row build the order intent, run the canary caps, and record
    the fully-formed order payload (the exact create_order kwargs +
    the wire body the client would send) against a RecordingClient
    that has no network capability at all. No client is constructed,
    no secret is fetched, nothing can reach the venue. Output:
    dry_run_orders.jsonl in this directory.
  live: requires the full arm (config.live_armed(): PROP_EXEC_LIVE=1,
    KALSHI_PROD_QUOTES_ARMED=1, LIVE.LOCK removed by the owner).
    Startup reconciliation against the venue is mandatory and halts
    on anything unexplained; then each FIRE row is cap-checked,
    submitted as a GTC limit at the decision price, and polled for
    fills. Results append to prop_exec_orders.jsonl; the slate
    ledger persists to prop_exec_state.json.
  --reconcile-only: read-only account reconciliation through the
    production-readonly client (the game-line executor's shadow
    smoke precedent: that client refuses every non-GET at the
    request layer). Constructs no order-capable client.
  --cancel ORDER_ID --ticker T: cancel one resting order (live arm
    required; cancel is a write).

Usage:
  python3 prop_executor.py --decisions decisions.jsonl [--mode dry|live]
  python3 prop_executor.py --reconcile-only
  python3 prop_executor.py --cancel ORDER_ID --ticker KXNBAREB-...
"""
import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import config as cfg_mod
import orders as orders_mod
import ledger as ledger_mod
from config import PropExecConfig
from ledger import SlateLedger, check_caps

DRY_OUT_F = os.path.join(HERE, "dry_run_orders.jsonl")
ORDERS_F = os.path.join(HERE, "prop_exec_orders.jsonl")


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def append_jsonl(path, row):
    with open(path, "a") as f:
        f.write(json.dumps(row) + "\n")


def load_decisions(path):
    rows = []
    with open(path) as f:
        for ln in f:
            ln = ln.strip()
            if ln:
                rows.append(json.loads(ln))
    return rows


class RecordingClient:
    """Dry-mode stand-in for KalshiClient: records create_order
    kwargs and returns a synthetic acknowledgement. It has no
    session, no credentials, and no method that can touch the
    network — the strongest form of the dry guarantee."""

    def __init__(self):
        self.calls = []

    def create_order(self, **kwargs):
        self.calls.append(kwargs)
        return {"order": {"order_id": "DRY-RUN-NO-ORDER"}}


def run_dry(decisions_path, cfg, out_path=DRY_OUT_F):
    rows = load_decisions(decisions_path)
    led = SlateLedger()          # in-memory; dry mode persists nothing
    stub = RecordingClient()
    n_fire = n_ok = n_refused = 0
    for row in rows:
        if row.get("reason") != "FIRE":
            continue
        n_fire += 1
        rec = {"kind": "DRY_ORDER", "ts_utc": now_iso(),
               "ticker": row.get("ticker"), "player": row.get("player"),
               "game": row.get("game"), "date": row.get("date")}
        try:
            intent = orders_mod.intent_from_fire(row)
        except orders_mod.DecisionError as e:
            rec.update(verdict="REFUSED", reason="BAD_DECISION",
                       detail=str(e))
            append_jsonl(out_path, rec)
            n_refused += 1
            continue
        refusal = check_caps(intent, led, cfg,
                             cfg_mod.kill_switch_active())
        if refusal:
            rec.update(verdict="REFUSED", reason=refusal,
                       stake_usd=intent.stake_usd)
            append_jsonl(out_path, rec)
            n_refused += 1
            continue
        kwargs = orders_mod.build_create_kwargs(intent)
        ack = stub.create_order(**kwargs)     # recorded, never sent
        led.record_submission(intent)
        rec.update(verdict="WOULD_SUBMIT",
                   client_order_id=intent.client_order_id,
                   stake_usd=intent.stake_usd,
                   create_order_kwargs=kwargs,
                   wire_body=orders_mod.wire_body_preview(intent),
                   ack_order_id=ack["order"]["order_id"])
        append_jsonl(out_path, rec)
        n_ok += 1
    print(f"dry run: {n_fire} FIRE rows, {n_ok} would submit, "
          f"{n_refused} refused; payloads in {out_path}; "
          f"network calls: 0 (RecordingClient only)")
    return 0


def run_reconcile_only(cfg, log):
    import prop_venue
    led = SlateLedger.load(cfg_mod.STATE_PATH)
    ven = prop_venue.build_readonly_venue(cfg, log)
    res = ven.reconcile(led)
    bal = None
    try:
        b = ven.client().get_balance()
        bal = b.get("balance_dollars")
    except Exception as e:
        log(f"balance read failed: {e}")
    log(f"reconcile-only (read-only client): ok={res.ok} "
        f"balance=${bal} KXNBAREB positions={res.positions or 'none'} "
        f"resting={len(res.resting_orders)} "
        f"unexplained_positions={res.unexplained_positions or 'none'} "
        f"unexplained_orders={len(res.unexplained_orders)}")
    return 0 if res.ok else 3


def run_live(decisions_path, cfg, log):
    import prop_venue
    led = SlateLedger.load(cfg_mod.STATE_PATH)
    ven = prop_venue.build_live_venue(cfg, log,
                                      armed_check=cfg_mod.live_armed)
    res = ven.reconcile(led)
    if not res.ok:
        log(f"HALT_RECONCILE: unexplained positions="
            f"{res.unexplained_positions} unexplained orders="
            f"{[o.get('order_id') for o in res.unexplained_orders]}; "
            f"no entries taken")
        append_jsonl(ORDERS_F, {"kind": "HALT_RECONCILE",
                                "ts_utc": now_iso(),
                                "unexplained_positions":
                                    res.unexplained_positions,
                                "unexplained_orders":
                                    [o.get("order_id")
                                     for o in res.unexplained_orders]})
        return 3
    log(f"startup reconcile OK; KXNBAREB positions="
        f"{res.positions or 'none'} resting={len(res.resting_orders)}")
    for row in load_decisions(decisions_path):
        if row.get("reason") != "FIRE":
            continue
        try:
            intent = orders_mod.intent_from_fire(row)
        except orders_mod.DecisionError as e:
            log(f"REFUSED BAD_DECISION {row.get('ticker')}: {e}")
            continue
        refusal = check_caps(intent, led, cfg,
                             cfg_mod.kill_switch_active())
        if refusal:
            log(f"REFUSED {refusal} {intent.ticker} "
                f"stake=${intent.stake_usd}")
            append_jsonl(ORDERS_F, {
                "kind": "REFUSED", "ts_utc": now_iso(),
                "ticker": intent.ticker, "reason": refusal,
                "client_order_id": intent.client_order_id,
                "stake_usd": intent.stake_usd})
            continue
        result = ven.submit_limit(intent)
        led.record_submission(intent)
        led.save(cfg_mod.STATE_PATH)
        log(f"{result.status} {intent.ticker} "
            f"contracts={result.contracts} vwap={result.vwap} "
            f"fees={result.fees} order={result.order_id}")
        append_jsonl(ORDERS_F, {
            "kind": "SUBMIT_RESULT", "ts_utc": now_iso(),
            "ticker": intent.ticker, "player": intent.player,
            "side": intent.side, "limit_price": intent.limit_price,
            "contracts_intended": intent.contracts,
            "client_order_id": intent.client_order_id,
            "status": result.status, "contracts": result.contracts,
            "vwap": result.vwap, "fees": result.fees,
            "order_id": result.order_id,
            "geo_blocks": result.geo_blocks, "notes": result.notes})
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--decisions",
                    help="desk decisions JSONL (dry/live modes)")
    ap.add_argument("--mode", choices=["dry", "live"], default="dry")
    ap.add_argument("--reconcile-only", action="store_true")
    ap.add_argument("--cancel", metavar="ORDER_ID")
    ap.add_argument("--ticker")
    args = ap.parse_args()
    cfg = PropExecConfig.load()

    def log(msg):
        print(f"[{now_iso()}] {msg}", flush=True)

    if args.reconcile_only:
        return run_reconcile_only(cfg, log)

    if args.cancel:
        if not cfg_mod.live_armed():
            print("REFUSED: cancel is a write and requires the full "
                  "arm (PROP_EXEC_LIVE=1, KALSHI_PROD_QUOTES_ARMED=1, "
                  "LIVE.LOCK removed). Nothing was sent.", flush=True)
            return 2
        if not args.ticker:
            print("REFUSED: --cancel requires --ticker", flush=True)
            return 2
        import prop_venue
        ven = prop_venue.build_live_venue(cfg, log,
                                          armed_check=cfg_mod.live_armed)
        out = ven.cancel(args.cancel, args.ticker)
        log(f"cancel {args.cancel}: still_resting="
            f"{out['still_resting']} fills={out['fills']}")
        return 0

    if not args.decisions:
        print("REFUSED: --decisions is required for dry/live modes",
              flush=True)
        return 2

    if args.mode == "live":
        if not cfg_mod.live_armed():
            print("REFUSED: live mode requested but the prop order "
                  "path is not armed. Arming requires ALL of: "
                  "PROP_EXEC_LIVE=1, KALSHI_PROD_QUOTES_ARMED=1, and "
                  "LIVE.LOCK removed by the owner (see README). No "
                  "client was constructed; nothing was submitted.",
                  flush=True)
            return 2
        import fcntl
        lf = open(os.path.join(HERE, ".prop_executor.lock"), "w")
        try:
            fcntl.flock(lf, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("another prop executor instance holds the lock; "
                  "exiting", flush=True)
            return 0
        return run_live(args.decisions, cfg, log)

    return run_dry(args.decisions, cfg)


if __name__ == "__main__":
    sys.exit(main())
