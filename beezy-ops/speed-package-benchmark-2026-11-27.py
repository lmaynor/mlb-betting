"""Speed-package benchmark: serial (eval_workers=1) vs pool (eval_workers=8)
submit-age distribution over REAL banked tape RFQs through the REAL quoter.

Input: Kalshi RFQ recorder tape chunks, segment 2 of 2026-11-26 (the MAK-02
filter build), prefix 2026-11-27 hour 00 UTC (6-7 PM CT Nov 26 -- the fill-test
quoter's own live evening window), downloaded read-only from
gs://concrete-crow-445205-m4-mlb-data/Kalshi/rfq_tape/production/2026-11-27/00*.jsonl
into /tmp/speed-bench/tape/.

Method (deliberate choices, all documented in the build memo):
- The existing dry-run harness cannot produce this comparison: it replays tape
  records through evaluate_fire only -- no pricer, no queue, no submit path.
  This bench instead feeds the tape's raw `rfq` payloads through the full
  FillTestQuoter (parse -> real KalshiRFQPricer -> classifier -> tip-off gate
  -> evaluate_fire -> check-and-book -> DryRunClient submit).
- The fair book is rebuilt from the tape's own fire-record leg snapshots
  (269 distinct tickers), so the pricer prices real payloads at roughly the
  recorder's vintage. Leg updated_ts is set far-future so the staleness gate
  never binds mid-run in either mode (a harness book, not a live feed).
- The recorder's stored payload is trimmed: it lacks target_cost_dollars,
  which the live wire DID carry that evening (proven by the quoter's own
  size_fields capture). It is restored from the record's parsed
  target_cost_dollars_num so the cash-path sizer sees the live shape.
- Gate snapshot: every game_key in the snapshot pool is "pre" with a fresh
  fetched_at per call (mirrors the ESPN poller's fresh-snapshot semantics);
  the gate check itself runs in the path, its verdict is uniformly pregame.
- Burst feed: every RFQ is stamped created at the burst release instant and
  submitted in tape order as fast as intake accepts. Ages therefore measure
  pure queue+evaluation latency under a burst -- the live intake pattern
  (5s poll dumps of ~100 open RFQs) is bursty in the same way, only smaller.
- Caps/balance are inflated (and the caps_only_test startup ceiling patched
  in-process) so the aggregate cap cannot truncate the quotable sample; the
  pricing path is untouched. queue_max_age_sec is set huge so the live
  dequeue budget never binds: the bench isolates pool throughput.
- DryRunClient submit is instant: the live REST submit cost (~0.1-0.3s) is
  excluded from BOTH modes identically.
- Comparison set: RFQ ids that produced a QUOTED record in BOTH runs.
"""

from __future__ import annotations

import glob
import json
import os
import statistics
import sys
import time
from datetime import datetime, timezone

sys.path.insert(0, os.path.expanduser("~/workspace/mlb-betting-gatefix"))

import mlb.execution.kalshi.rfq_fill_test as ft
from ev.kalshi_rfq_pricer import InMemoryFairBook, KalshiRFQPricer, LegFairValue, PricerConfig
from mlb.execution.kalshi.espn_tipoff import GameState, GameStateSnapshot, TipoffGate
from mlb.execution.kalshi.rfq_fill_test import (
    ENABLE_ENV,
    DecisionLog,
    DryRunClient,
    FillTestConfig,
    FillTestQuoter,
)
from mlb.execution.kalshi.rfq_maker import RFQConfig, RFQLedger, RFQMaker, RFQRiskGate

TAPE_GLOB = "/tmp/speed-bench/tape/0*.jsonl"
OUT_JSON = "/tmp/speed-bench/bench_result.json"


class _Flags:
    def flags(self):
        return (True, False, True)


def _iso(epoch: float) -> str:
    return datetime.fromtimestamp(epoch, timezone.utc).isoformat().replace("+00:00", "Z")


def load_sample():
    records = []
    for fn in sorted(glob.glob(TAPE_GLOB)):
        with open(fn, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                if isinstance(rec, dict) and rec.get("kind") == "rfq" and isinstance(rec.get("rfq"), dict):
                    records.append(rec)
    records.sort(key=lambda r: float(r.get("ts") or 0.0))
    return records


def build_book(records, base_ts: float) -> InMemoryFairBook:
    by_ticker: dict[str, LegFairValue] = {}
    for rec in records:
        for leg in rec.get("legs") or ():
            ticker = leg.get("ticker")
            if not ticker or ticker in by_ticker:
                continue
            try:
                by_ticker[ticker] = LegFairValue(
                    ticker=ticker,
                    sport=str(leg.get("sport") or "nfl"),
                    game_key=str(leg.get("game_key") or ""),
                    market_class=str(leg.get("market_class") or "player_prop"),
                    player_norm=leg.get("player_norm"),
                    stat=str(leg.get("stat") or ""),
                    strike=float(leg.get("strike") or 0.0),
                    p_cons_yes=float(leg.get("p_cons_yes")),
                    n_books=int(leg.get("n_books") or 0),
                    disp=float(leg.get("disp") or 0.0),
                    p_model_yes=leg.get("p_model_yes"),
                    pooled=bool(leg.get("pooled")),
                    updated_ts=base_ts + 1e6,
                    is_hot_scratch=bool(leg.get("is_hot_scratch")),
                    p_max=leg.get("p_max"),
                    protected=bool(leg.get("protected")),
                    team=leg.get("team"),
                )
            except (TypeError, ValueError):
                continue
    book = InMemoryFairBook()
    book.replace_all(list(by_ticker.values()))
    return book


def run_mode(records, book, game_keys, *, workers: int, base_ts: float, log_path: str) -> dict:
    ft.CAPS_ONLY_TEST_MAX_BANKROLL = 1e12  # bench-only: keep the startup ceiling out of the way
    cfg = FillTestConfig(
        sizing_mode="caps_only_test",
        per_quote_collateral_cap=1e9,
        aggregate_cap_abs=1e9,
        eval_workers=workers,
        queue_max_age_sec=1e9,
    )
    client = DryRunClient(balance=1e9)
    ledger = RFQLedger(":memory:")
    pricer = KalshiRFQPricer(book, PricerConfig())
    risk_gate = RFQRiskGate(RFQConfig(), ledger, "live")
    maker = RFQMaker(pricer, risk_gate, ledger, client, mode="live", env={"KALSHI_RFQ_LIVE": "1"})
    pricer.inventory_fn = maker.inventory

    games = {
        k: GameState(game_key=k, event_id=f"ev-{i}", start_ts=base_ts + 86400.0,
                     state="pre", detail="STATUS_SCHEDULED", home="H", away="A")
        for i, k in enumerate(sorted(game_keys))
    }

    def snapshot_provider():
        return GameStateSnapshot(games=games, fetched_at=time.time(), source="bench")

    decision_log = DecisionLog(path=log_path)
    quoter = FillTestQuoter(
        pricer=pricer,
        client=client,
        ledger=ledger,
        maker=maker,
        gate=TipoffGate(buffer_sec=cfg.tipoff_buffer_sec, max_snapshot_age_sec=cfg.snapshot_max_age_sec),
        snapshot_provider=snapshot_provider,
        flag_source=_Flags(),
        balance_provider=lambda: 1e9,
        decision_log=decision_log,
        cfg=cfg,
        env={ENABLE_ENV: "1"},
    )
    quoter.start()
    quoter.start_eval_pool()
    t0 = time.time()
    submitted = 0
    for rec in records:
        msg = dict(rec["rfq"])
        if rec.get("target_cost_dollars_num") is not None:
            msg["target_cost_dollars"] = f"{float(rec['target_cost_dollars_num']):.4f}"
        msg["created_ts"] = _iso(base_ts)
        if quoter.submit_rfq_created(msg, base_ts):
            submitted += 1
    idle = quoter.wait_for_eval_idle(timeout=1800.0)
    wall = time.time() - t0
    quoter.stop_eval_pool()

    ages: dict[str, float] = {}
    eval_count = 0
    with open(log_path, encoding="ascii") as fh:
        for line in fh:
            row = json.loads(line)
            if row.get("event") == "EVALUATION":
                eval_count += 1
            if row.get("event") == "QUOTED" and row.get("rfq_age_at_submit_sec") is not None:
                ages[str(row["rfq_id"])] = float(row["rfq_age_at_submit_sec"])
    return {
        "workers": workers,
        "submitted": submitted,
        "idle_reached": idle,
        "wall_sec": round(wall, 3),
        "evaluations": eval_count,
        "quoted": len(ages),
        "ages": ages,
    }


def pct(values, q):
    s = sorted(values)
    idx = min(len(s) - 1, max(0, int(round(q * (len(s) - 1)))))
    return s[idx]


def main() -> int:
    records = load_sample()
    print(f"sample: {len(records)} tape RFQ records")
    base_ts = time.time()
    book = build_book(records, base_ts)
    print(f"book: {len(book)} leg tickers")
    game_keys = set()
    for rec in records:
        for leg in rec.get("legs") or ():
            if leg.get("game_key"):
                game_keys.add(str(leg["game_key"]))

    results = {}
    for workers in (1, 8):
        base_ts = time.time()
        res = run_mode(records, book, game_keys, workers=workers, base_ts=base_ts,
                       log_path=f"/tmp/speed-bench/decisions_w{workers}.jsonl")
        results[workers] = res
        print(f"workers={workers}: submitted={res['submitted']} evals={res['evaluations']} "
              f"quoted={res['quoted']} wall={res['wall_sec']}s idle={res['idle_reached']}")

    common = sorted(set(results[1]["ages"]) & set(results[8]["ages"]))
    summary = {"sample_records": len(records), "book_tickers": len(book), "common_quoted": len(common)}
    for workers in (1, 8):
        ages = [results[workers]["ages"][rid] for rid in common]
        summary[f"workers_{workers}"] = {
            "wall_sec": results[workers]["wall_sec"],
            "evaluations": results[workers]["evaluations"],
            "quoted_total": results[workers]["quoted"],
            "common_median_age_sec": round(statistics.median(ages), 3) if ages else None,
            "common_p90_age_sec": round(pct(ages, 0.90), 3) if ages else None,
            "common_max_age_sec": round(max(ages), 3) if ages else None,
        }
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2, sort_keys=True)
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
