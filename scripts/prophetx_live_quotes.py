"""scripts/prophetx_live_quotes.py -- ProphetX two-sided game-lines quoting CLI (built DARK).

Subcommands:
- `check`: read-only account balance + GCS ENABLE/STOP flag inspection (never places orders).
- `dry-run`: offline replay of banked probe JSONL rows using `DryRunClient` and worst-case
  `ExposureBook` accounting; never imports or constructs `ProphetXClient` and never reads flags.
- `live`: refuses with exit code 2 unless all 6 safety/precondition checks pass in exact order.
"""

from __future__ import annotations

import argparse
import glob
import json
import logging
import os
import signal
import sys
import time
import uuid
from dataclasses import replace
from typing import Any, Callable, Mapping

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mlb.execution.prophetx.books import (  # noqa: E402
    TOURNAMENTS,
    views_from_markets,
    views_from_probe_rows,
)
from mlb.execution.prophetx.fairs import BookMidFairProvider, FileFairProvider  # noqa: E402
from mlb.execution.prophetx.quoter import (  # noqa: E402
    ENABLE_ENV,
    ENABLE_KEY,
    STOP_KEY,
    DecisionLog,
    DryRunClient,
    ExposureBook,
    GcsFlagSource,
    ProphetXQuoter,
    ProphetXQuoterConfig,
    build_orders_client,
    evaluate_market,
)

log = logging.getLogger("prophetx_live_quotes")

# RUL-20261124 baseline ProphetX allocation assumption for offline dry-run replay.
DEFAULT_DRYRUN_BALANCE = 200.00
_ORDERS_ARMED_ENV = "PROPHETX_PROD_ORDERS_ARMED"
_TOURNAMENT_NAME_TO_ID = {name.upper(): tid for tid, name in TOURNAMENTS.items()}


def _config_from_args(args: argparse.Namespace) -> ProphetXQuoterConfig:
    cfg = ProphetXQuoterConfig()
    if getattr(args, "offset", None) is not None:
        cfg = replace(cfg, quote_offset=float(args.offset))
    if getattr(args, "fee_coef", None) is not None:
        cfg = replace(cfg, fee_coef=float(args.fee_coef))
    if getattr(args, "base_quote", None) is not None:
        cfg = replace(cfg, base_quote_usd=float(args.base_quote))
    if getattr(args, "per_quote_cap", None) is not None:
        cfg = replace(cfg, per_quote_cap_usd=float(args.per_quote_cap))
    if getattr(args, "aggregate_cap", None) is not None:
        cfg = replace(cfg, aggregate_cap_usd=float(args.aggregate_cap))
    return cfg


def run_check() -> int:
    """Inspect readonly ProphetX balance and GCS ENABLE/STOP flags without constructing an orders client."""
    from mlb.execution.prophetx.client import ProphetXClient
    from mlb_core.storage import exists as storage_exists

    client = ProphetXClient(environment="production-readonly")
    client.login()
    bal = client.get_balance()

    flags_unreadable = False
    enable_flag = False
    stop_flag = False
    try:
        enable_flag = bool(storage_exists(ENABLE_KEY))
        stop_flag = bool(storage_exists(STOP_KEY))
    except Exception:  # noqa: BLE001
        flags_unreadable = True

    out: dict[str, Any] = {
        "balance": bal.get("balance"),
        "matched_order_balance": bal.get("matched_order_balance"),
        "unmatched_order_balance": bal.get("unmatched_order_balance"),
        "enable_flag": enable_flag,
        "stop_flag": stop_flag,
    }
    if flags_unreadable:
        out["flags_unreadable"] = True
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


def run_dry_run(
    probe_dir: str,
    *,
    balance: float = DEFAULT_DRYRUN_BALANCE,
    out_path: str | None = "data/prophetx_live_quotes/dryrun_decisions.jsonl",
    cfg: ProphetXQuoterConfig = ProphetXQuoterConfig(),
    fairs_file: str | None = None,
) -> dict[str, Any]:
    """Offline dry-run replay over banked probe JSONL files (zero network, no ProphetXClient)."""
    rows: list[dict[str, Any]] = []
    for path in sorted(glob.glob(os.path.join(probe_dir, "*.jsonl"))):
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                text = line.strip()
                if not text:
                    continue
                try:
                    rec = json.loads(text)
                except ValueError:
                    continue
                if isinstance(rec, dict):
                    rows.append(rec)

    views, _stats = views_from_probe_rows(rows)
    fair_provider = FileFairProvider(fairs_file) if fairs_file else BookMidFairProvider()
    client = DryRunClient(balance=float(balance))
    exposure = ExposureBook()
    decision_log = DecisionLog(path=out_path, storage_prefix=None)

    quoted_markets = 0
    quoted_sides = 0
    skips: dict[str, int] = {}

    for view in views:
        fair = fair_provider.fair_prob0(view)
        ev = evaluate_market(
            view,
            fair,
            cfg=cfg,
            balance=float(balance),
            committed=exposure.committed(),
            net_inventory_usd=exposure.net_inventory(view.market_id),
            now=view.sample_ts,
        )
        decision_log.record(
            {
                "event": "EVALUATION",
                "event_id": ev.event_id,
                "market_id": ev.market_id,
                "outcome": ev.outcome,
                "reason": ev.reason,
                "sides": [
                    {
                        "strike_id": s.strike_id,
                        "outcome_index": s.outcome_index,
                        "outcome_name": s.outcome_name,
                        "american_price": s.american_price,
                        "target_prob": s.target_prob,
                        "stake_usd": s.stake_usd,
                    }
                    for s in ev.sides
                ],
                "committed_after": ev.committed_after,
                "ts": view.sample_ts,
            }
        )
        if ev.outcome == "QUOTED":
            quoted_markets += 1
            for side in ev.sides:
                external_id = uuid.uuid4().hex
                resp = client.submit_order(
                    strike_id=side.strike_id,
                    price=side.american_price,
                    quantity=side.stake_usd,
                    external_id=external_id,
                    order_strategy="ALO",
                )
                exposure.add_open(external_id, side.stake_usd)
                quoted_sides += 1
                decision_log.record(
                    {
                        "event": "QUOTED",
                        "event_id": ev.event_id,
                        "market_id": ev.market_id,
                        "external_id": external_id,
                        "order_id": resp.get("order_id", ""),
                        "strike_id": side.strike_id,
                        "outcome_index": side.outcome_index,
                        "american_price": side.american_price,
                        "stake_usd": side.stake_usd,
                        "outcome": "QUOTED",
                        "reason": "",
                        "committed_after": exposure.committed(),
                        "ts": view.sample_ts,
                    }
                )
        else:
            skips[ev.reason] = skips.get(ev.reason, 0) + 1

    return {
        "views": len(views),
        "quoted_markets": quoted_markets,
        "quoted_sides": quoted_sides,
        "committed_usd": round(exposure.committed(), 6),
        "skips": dict(sorted(skips.items())),
        "balance_assumption": float(balance),
    }


def check_live_preconditions(
    env: Mapping[str, str] | None = None,
    fairs_file: str | None = None,
    *,
    exists_fn: Callable[[str], bool] | None = None,
    readonly_client_factory: Callable[..., Any] | None = None,
) -> str | None:
    """Verify all 6 live preconditions in exact order; return first missing name or None."""
    environ = os.environ if env is None else env
    if environ.get(ENABLE_ENV) != "1":
        return ENABLE_ENV
    if environ.get(_ORDERS_ARMED_ENV) != "1":
        return _ORDERS_ARMED_ENV
    if not (environ.get("PROPHETX_ACCESS_KEY") and environ.get("PROPHETX_SECRET_KEY")):
        return "PROPHETX_ACCESS_KEY/PROPHETX_SECRET_KEY"
    if not fairs_file or not os.path.isfile(fairs_file):
        return "--fairs-file"

    try:
        if exists_fn is None:
            from mlb_core.storage import exists as exists_fn
        enabled = bool(exists_fn(ENABLE_KEY))
        stopped = bool(exists_fn(STOP_KEY))
    except Exception:  # noqa: BLE001
        return "gcs_flags_unreadable"
    if stopped:
        return "gcs_stop_flag"
    if not enabled:
        return "gcs_enable_flag"

    try:
        if readonly_client_factory is None:
            from mlb.execution.prophetx.client import ProphetXClient as readonly_client_factory
        client = readonly_client_factory(
            environ.get("PROPHETX_ACCESS_KEY"),
            environ.get("PROPHETX_SECRET_KEY"),
            environment="production-readonly",
            env=environ,
        )
        client.login()
        client.available_balance()
    except Exception:  # noqa: BLE001
        return "prophetx_login_or_balance"

    return None


def _parse_tournaments(spec: str) -> list[int]:
    ids: list[int] = []
    for raw in (spec or "").split(","):
        tok = raw.strip().upper()
        if not tok:
            continue
        if tok in _TOURNAMENT_NAME_TO_ID:
            ids.append(_TOURNAMENT_NAME_TO_ID[tok])
        elif tok.isdigit():
            ids.append(int(tok))
        else:
            raise ValueError(f"unknown ProphetX tournament: {raw!r}")
    return ids


def run_live(args: argparse.Namespace) -> int:
    """Run live quoting loop after passing all 6 ordered preconditions."""
    missing = check_live_preconditions(os.environ, args.fairs_file)
    if missing is not None:
        print(f"missing precondition: {missing}", file=sys.stderr)
        return 2

    cfg = _config_from_args(args)
    tournament_ids = _parse_tournaments(args.tournaments)
    client = build_orders_client(
        os.environ.get("PROPHETX_ACCESS_KEY"),
        os.environ.get("PROPHETX_SECRET_KEY"),
    )
    fair_provider = FileFairProvider(args.fairs_file)
    flag_source = GcsFlagSource()
    decision_log = DecisionLog(path=args.decision_log, storage_prefix=args.decision_log_prefix)
    quoter = ProphetXQuoter(client, fair_provider, flag_source, decision_log, cfg=cfg)
    quoter.start()

    shutdown_requested = False

    def _on_signal(_signum, _frame):
        nonlocal shutdown_requested
        shutdown_requested = True

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(sig, _on_signal)
        except (ValueError, RuntimeError):
            pass

    cycles = 0
    try:
        while not shutdown_requested:
            try:
                fair_provider.reload()
            except Exception as exc:  # noqa: BLE001
                log.warning("fairs reload failed (using prior snapshot): %r", exc)

            now = time.time()
            min_start = now + cfg.window_close_min * 60.0
            max_start = now + (cfg.window_open_min + 60.0) * 60.0
            views = []
            for tid in tournament_ids:
                try:
                    events = client.get_sport_events(tid)
                except Exception as exc:  # noqa: BLE001
                    log.warning("get_sport_events(%s) failed: %r", tid, exc)
                    continue
                for event in events:
                    if not isinstance(event, dict):
                        continue
                    status = event.get("status") or event.get("event_status")
                    if status != "not_started":
                        continue
                    from mlb.execution.prophetx.books import parse_ts

                    sched_dt = parse_ts(event.get("scheduled") or event.get("scheduled_utc"))
                    if sched_dt is None:
                        continue
                    sched_ts = sched_dt.timestamp()
                    if not (min_start <= sched_ts <= max_start):
                        continue
                    event_id = event.get("event_id") or event.get("id")
                    if not event_id:
                        continue
                    try:
                        markets = client.get_markets(event_id)
                    except Exception as exc:  # noqa: BLE001
                        log.warning("get_markets(%s) failed: %r", event_id, exc)
                        continue
                    views.extend(views_from_markets(event, markets, now=time.time()))

            quoter.quote_cycle(views)
            cycles += 1

            _, stopped, readable = flag_source.flags()
            if stopped or not readable:
                break
            if args.max_cycles and cycles >= args.max_cycles:
                break
            if shutdown_requested:
                break
            time.sleep(max(0.0, float(args.cycle_sec)))
    finally:
        if shutdown_requested:
            quoter.cancel_all_open("SHUTDOWN")
        decision_log.flush()

    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="ProphetX two-sided game-lines quoting CLI (built DARK)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("check", help="Read-only balance and GCS flag inspection")

    dry = sub.add_parser("dry-run", help="Offline replay of banked probe JSONL files")
    dry.add_argument("--probe-dir", required=True)
    dry.add_argument("--fairs-file", default=None)
    dry.add_argument(
        "--balance",
        type=float,
        default=DEFAULT_DRYRUN_BALANCE,
        help="RUL-20261124 baseline ProphetX allocation assumption (default: 200.00)",
    )
    dry.add_argument("--out", default="data/prophetx_live_quotes/dryrun_decisions.jsonl")
    dry.add_argument("--offset", type=float, default=None)
    dry.add_argument("--fee-coef", type=float, default=None, help="Sensitivity override of the published fee coefficient (default: published maker 0.01)")
    dry.add_argument("--base-quote", type=float, default=None)
    dry.add_argument("--per-quote-cap", type=float, default=None)
    dry.add_argument("--aggregate-cap", type=float, default=None)

    live = sub.add_parser("live", help="Live production quoting (refuses unless all preconditions hold)")
    live.add_argument("--fairs-file", default=None)
    live.add_argument("--decision-log", default="data/prophetx_live_quotes/live_decisions.jsonl")
    live.add_argument("--decision-log-prefix", default="ProphetX/live_quotes/decisions")
    live.add_argument("--tournaments", default="NFL,NBA,NCAAF")
    live.add_argument("--max-cycles", type=int, default=0)
    live.add_argument("--cycle-sec", type=float, default=120.0)
    live.add_argument("--offset", type=float, default=None)
    live.add_argument("--fee-coef", type=float, default=None, help="Sensitivity override of the published fee coefficient (default: published maker 0.01)")
    live.add_argument("--base-quote", type=float, default=None)
    live.add_argument("--per-quote-cap", type=float, default=None)
    live.add_argument("--aggregate-cap", type=float, default=None)
    return ap


def main(argv: list[str] | None = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    if args.cmd == "check":
        return run_check()
    if args.cmd == "dry-run":
        cfg = _config_from_args(args)
        summary = run_dry_run(
            args.probe_dir,
            balance=args.balance,
            out_path=args.out,
            cfg=cfg,
            fairs_file=args.fairs_file,
        )
        print(json.dumps(summary, indent=2, sort_keys=True))
        return 0
    if args.cmd == "live":
        return run_live(args)
    return 2


if __name__ == "__main__":
    sys.exit(main())
