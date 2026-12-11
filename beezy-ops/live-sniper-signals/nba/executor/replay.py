#!/usr/bin/env python3
"""Replay tonight's banked NBA tapes through the executor in shadow
(tape-backend) mode and compare against the paper desk's actual
decisions, trade for trade.

Determinism note: the live desk ingested the three tapes in 1-second
passes (fastml, then books, then ESPN within each pass). The replay
approximates that interleaving by bucketing every row by its receive
second and ordering sources fastml < books < witness < espn inside
each bucket. Any residual divergence is listed in the report with the
desk's and the executor's values side by side.

Runs:
  parity (default): ExecutorConfig(parity_mode=True) — every live-only
    rule off. This is the trade-for-trade comparison.
  --live-config: a second pass with the live risk rules on (adverse
    stop, day caps, daily-loss halt; canary does not apply to the tape
    backend). Divergences here are EXPECTED and are the point: they
    show what the live rules would have changed.
  --with-witness: attach the BestBook witness (normalized tape) to the
    parity pass and count how many decisions it changes. Tonight the
    BestBook bank only starts ~03:40Z, so witness coverage covers the
    late window (chiefly MINSAC, which produced no desk signals).

Outputs (in --out dir): shadow_signals.jsonl, shadow_trades.jsonl,
divergence_report.md (and *_liveconfig variants for the second pass).
"""
import argparse
import json
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
NBA_DIR = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, NBA_DIR)

from config import ExecutorConfig
from engine import Engine
from fair import AnchoredSternFair
from backends import TapeBackend
import witness as witness_mod
import nba_paper_desk as desk_mod

ESPN_F = os.path.join(NBA_DIR, "nba_espn_events.jsonl")
FASTML_F = os.path.join(NBA_DIR, "nba_kalshi_books_fastml.jsonl")
BOOKS_F = os.path.join(NBA_DIR, "nba_kalshi_books.jsonl")
STATE_F = os.path.join(NBA_DIR, "nba_paper_state.json")
DESK_TRADES_F = os.path.join(NBA_DIR, "nba_paper_trades.jsonl")
DESK_SIGNALS_F = os.path.join(NBA_DIR, "nba_paper_signals.jsonl")

SRC_ORDER = {"fastml": 0, "books": 1, "witness": 2, "espn": 3}


def load_rows(path, keep):
    out = []
    with open(path, "rb") as f:
        for raw in f:
            try:
                line = raw.decode("utf-8", "replace")
            except Exception:
                continue
            if not keep(line):
                continue
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return out


def build_stream(games, with_witness):
    evs = [g["ev"] for g in games.values()]
    gids = list(games.keys())
    tickers = [g["ev"] + "-" + g[s] for g in games.values()
               for s in ("home", "away")]
    stream = []          # (bucket, src_order, seq, source, row)
    seq = 0

    def add(source, rows):
        nonlocal seq
        for r in rows:
            stream.append((int(r["t"]), SRC_ORDER[source], seq, source, r))
            seq += 1

    add("fastml", load_rows(
        FASTML_F, lambda ln: '"series": "KXNBAGAME"' in ln
        and any(ev in ln for ev in evs)))
    add("books", load_rows(
        BOOKS_F, lambda ln: '"series": "KXNBAGAME"' in ln
        and any(ev in ln for ev in evs)))
    add("espn", load_rows(
        ESPN_F, lambda ln: any(f'"gid": "{g}"' in ln for g in gids)))
    if with_witness and os.path.exists(witness_mod.NORMALIZED_TAPE):
        add("witness", load_rows(
            witness_mod.NORMALIZED_TAPE,
            lambda ln: '"book": "kalshi"' in ln
            and any(f'"tk": "{tk}"' in ln for tk in tickers)))
    stream.sort(key=lambda x: (x[0], x[1], x[2]))
    return stream


def run_pass(games, stream, live_start, cfg, wit):
    rows = {"signal": [], "trade": [], "order": []}
    clock = {"t": live_start}

    def record(kind, row):
        rows[kind].append(row)

    def log(msg):
        pass

    engine = Engine(games, AnchoredSternFair(qual_dwp_c=cfg.qual_dwp_c),
                    cfg, TapeBackend(), record, log,
                    now_fn=lambda: clock["t"],
                    session_start=live_start,
                    kill_check=lambda: False, witness=wit)
    for _, _, _, source, r in stream:
        clock["t"] = r["t"]
        if source == "espn":
            engine.ingest_espn_row(r)
        elif source == "witness":
            engine.ingest_witness_row(r)
        else:
            engine.ingest_book_row(r)
        engine.sweep_stale_pending(r["t"])
    return engine, rows


def compare(desk_trades, my_trades):
    mine = {t["play_id"]: t for t in my_trades}
    desk = {t["play_id"]: t for t in desk_trades}
    matched, diverged, missing, extra = [], [], [], []
    for pid, d in desk.items():
        m = mine.get(pid)
        if m is None:
            missing.append((pid, d))
            continue
        diffs = []
        if int(m["contracts"]) != int(d["contracts"]):
            diffs.append(f"contracts desk={d['contracts']} "
                         f"exec={m['contracts']}")
        if abs(m["entry_price_c"] - d["entry_price_c"]) > 0.51:
            diffs.append(f"entry desk={d['entry_price_c']}c "
                         f"exec={m['entry_price_c']}c")
        if m["exit_kind"] != d["exit_kind"]:
            diffs.append(f"exit_kind desk={d['exit_kind']} "
                         f"exec={m['exit_kind']}")
        if abs(m["exit_price_c"] - d["exit_price_c"]) > 0.51:
            diffs.append(f"exit desk={d['exit_price_c']}c "
                         f"exec={m['exit_price_c']}c")
        if abs(m["pnl_usd"] - d["pnl_usd"]) > 0.03:
            diffs.append(f"pnl desk=${d['pnl_usd']} exec=${m['pnl_usd']}")
        (diverged if diffs else matched).append((pid, d, m, diffs))
    for pid, m in mine.items():
        if pid not in desk:
            extra.append((pid, m))
    return matched, diverged, missing, extra


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(HERE, "replay_out"))
    ap.add_argument("--live-config", action="store_true")
    ap.add_argument("--with-witness", action="store_true")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    games = desk_mod.GAMES
    with open(STATE_F) as f:
        live_start = json.load(f)["live_start"]
    desk_trades = [json.loads(ln) for ln in open(DESK_TRADES_F)
                   if ln.strip()]
    stream = build_stream(games, args.with_witness)
    print(f"replay: {len(stream)} rows, live_start={live_start}, "
          f"desk trades={len(desk_trades)}")

    wit = witness_mod.NormalizedWitness() if args.with_witness else None
    cfg = ExecutorConfig(parity_mode=True)
    if wit is not None:
        cfg.shadow_witness = True
    engine, rows = run_pass(games, stream, live_start, cfg, wit)
    with open(os.path.join(args.out, "shadow_signals.jsonl"), "w") as f:
        for r in rows["signal"]:
            f.write(json.dumps(r) + "\n")
    with open(os.path.join(args.out, "shadow_trades.jsonl"), "w") as f:
        for r in rows["trade"]:
            f.write(json.dumps(r) + "\n")
    matched, diverged, missing, extra = compare(desk_trades, rows["trade"])

    lines = ["# Replay divergence report — Nov 29, 2026 NBA tapes",
             "",
             f"Desk reference: {len(desk_trades)} closed trades "
             f"(nba_paper_trades.jsonl). Executor parity pass: "
             f"{len(rows['trade'])} trades, counters: "
             f"signals={engine.counters['signals']} "
             f"taken={engine.counters['taken']} "
             f"fills={engine.counters['fills']} "
             f"no_fill_converged={engine.counters['no_fill_converged']} "
             f"net_pnl=${engine.counters['net_pnl']}",
             ""]
    if wit is not None:
        lines += [f"BestBook witness: views="
                  f"{engine.counters.get('witness_views', 0)} "
                  f"changed={engine.counters.get('witness_changed', 0)} "
                  f"vetoes={engine.counters.get('witness_vetoes', 0)} "
                  f"promotes={engine.counters.get('witness_promotes', 0)} "
                  f"(witness bank starts ~03:40Z tonight; most desk "
                  f"signals predate it)", ""]
    lines.append(f"## Matched trade-for-trade: {len(matched)}")
    for pid, d, m, _ in matched:
        lines.append(f"- {d['code']} {d['side']} play {pid}: "
                     f"{d['contracts']}x @{d['entry_price_c']}c -> "
                     f"{d['exit_kind']} @{d['exit_price_c']}c "
                     f"pnl ${d['pnl_usd']}")
    lines.append("")
    lines.append(f"## Diverged: {len(diverged)}")
    for pid, d, m, diffs in diverged:
        lines.append(f"- {d['code']} {d['side']} play {pid}: "
                     + "; ".join(diffs))
    lines.append("")
    lines.append(f"## Desk trades the executor missed: {len(missing)}")
    for pid, d in missing:
        lines.append(f"- {d['code']} {d['side']} play {pid}: "
                     f"{d['contracts']}x @{d['entry_price_c']}c")
    lines.append("")
    lines.append(f"## Executor trades the desk did not take: {len(extra)}")
    for pid, m in extra:
        lines.append(f"- {m['code']} {m['side']} play {pid}: "
                     f"{m['contracts']}x @{m['entry_price_c']}c -> "
                     f"{m['exit_kind']} @{m['exit_price_c']}c")
    report = "\n".join(lines) + "\n"
    with open(os.path.join(args.out, "divergence_report.md"), "w") as f:
        f.write(report)
    print(report)

    if args.live_config:
        cfg2 = ExecutorConfig()          # live rules on
        engine2, rows2 = run_pass(games, stream, live_start, cfg2, None)
        with open(os.path.join(args.out, "shadow_trades_liveconfig.jsonl"),
                  "w") as f:
            for r in rows2["trade"]:
                f.write(json.dumps(r) + "\n")
        m2, d2, miss2, x2 = compare(desk_trades, rows2["trade"])
        print(f"live-config pass: trades={len(rows2['trade'])} "
              f"matched={len(m2)} diverged={len(d2)} "
              f"missed={len(miss2)} extra={len(x2)} "
              f"adverse_stops={engine2.counters['exits_adverse_stop']} "
              f"skips={engine2.counters['skips']}")
        with open(os.path.join(args.out,
                               "divergence_report_liveconfig.md"),
                  "w") as f:
            f.write(f"# Live-config replay vs desk\n\n"
                    f"matched={len(m2)} diverged={len(d2)} "
                    f"missed={len(miss2)} extra={len(x2)}\n\n"
                    + "\n".join(
                        [f"- missed {d['code']} play {pid}"
                         for pid, d in miss2]
                        + [f"- diverged {d['code']} play {pid}: "
                           + "; ".join(diffs)
                           for pid, d, m, diffs in d2]
                        + [f"- extra {m['code']} play {pid}"
                           for pid, m in x2]) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
