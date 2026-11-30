#!/usr/bin/env python3
"""BestBook API WebSocket recorder (evaluation lane, Nov 29 2026;
converted to STANDING infrastructure by the OPS-21 integration lane
the same night — no hard stop, NHL board added).

Subscribes to the NBA, NFL, NHL and CBB league boards on
wss://api.bestbook.app/v1/stream (CBB added Nov 30, 2026 for the
MOD-06 forward closing-line bank; game lines are what consumers
read, the board is banked as streamed, same as the other leagues)
and banks every message, with our UTC receive timestamp, to
bestbook_stream.jsonl. Feed-health events (connect, snapshot completion,
heartbeat live flags, live:false episodes, resyncs, errors, disconnects,
reconnects, 60s stats) go to bestbook_feed_health.log.

The API key is read from the BESTBOOK_KEY environment variable only
(supervisor pulls it from Secret Manager at launch). It is sent as an
Authorization header, never placed in the URL, never logged.

Protocol per https://bestbook.app/api : subscribe -> snapshot (last chunk has
done:true) -> update messages applied in order removed/lines/prices/
removed_prices; heartbeat every 15s of silence carries seq/live/ts; resync
means drop state, fresh snapshots follow. We bank raw messages; state
tracking here is only for health logging (snapshot sizes, live flag).

Standing operation: no hard stop (HARD_STOP_EPOCH is None; the fleet
watchdog owns liveness). The recorder exits rc 0 only on keyboard
interrupt; the supervisor restarts it on any other exit.
"""
import asyncio
import glob
import gzip
import json
import os
import shutil
import sys
import threading
import time
from datetime import datetime, timezone

import websockets

BASE = os.path.dirname(os.path.abspath(__file__))
STREAM_PATH = os.path.join(BASE, "bestbook_stream.jsonl")
SEGMENT_BYTES = 256 * 1024 * 1024  # roll + gzip the bank at this size
HEALTH_PATH = os.path.join(BASE, "bestbook_feed_health.log")
STATE_PATH = os.path.join(BASE, "bestbook_state.json")
WS_URL = "wss://api.bestbook.app/v1/stream"
HARD_STOP_EPOCH = None  # standing infrastructure (OPS-21): no hard stop
SUBS = [
    {"op": "subscribe", "id": "nba", "league": "nba"},
    {"op": "subscribe", "id": "nfl", "league": "nfl"},
    {"op": "subscribe", "id": "nhl", "league": "nhl"},
    {"op": "subscribe", "id": "cbb", "league": "cbb"},
]


def utcnow():
    return datetime.now(timezone.utc)


def iso(t=None):
    return (t or utcnow()).isoformat()


class Health:
    def __init__(self):
        self.f = open(HEALTH_PATH, "a", buffering=1)

    def log(self, kind, **kw):
        rec = {"ts": iso(), "kind": kind}
        rec.update(kw)
        self.f.write(json.dumps(rec) + "\n")


def _gzip_segment(path):
    gz = path + ".gz"
    with open(path, "rb") as fin, gzip.open(gz, "wb", compresslevel=6) as fout:
        shutil.copyfileobj(fin, fout, length=1024 * 1024)
    os.remove(path)


class Recorder:
    def __init__(self, key):
        self.key = key
        self.health = Health()
        self.stream = open(STREAM_PATH, "a", buffering=1)
        self.seg_bytes = os.path.getsize(STREAM_PATH) \
            if os.path.exists(STREAM_PATH) else 0
        existing = glob.glob(os.path.join(BASE, "bestbook_stream_seg*.jsonl*"))
        self.seg_idx = len(existing)
        self.msgs = 0
        self.bytes = 0
        self.by_type = {}
        self.live = None
        self.live_false_since = None
        self.snap = {}  # sub id -> {"msgs": n, "bytes": n, "lines": n}
        self.started = time.time()
        self.last_state_write = 0.0

    def maybe_roll(self):
        if self.seg_bytes < SEGMENT_BYTES:
            return
        self.stream.close()
        seg = os.path.join(BASE, f"bestbook_stream_seg{self.seg_idx:03d}.jsonl")
        os.replace(STREAM_PATH, seg)
        self.seg_idx += 1
        self.seg_bytes = 0
        self.stream = open(STREAM_PATH, "a", buffering=1)
        threading.Thread(target=_gzip_segment, args=(seg,),
                         daemon=True).start()
        self.health.log("segment_rolled", segment=os.path.basename(seg))

    def bank(self, raw, parsed):
        now = utcnow()
        rec = {"recv_t": now.timestamp(), "recv_utc": iso(now), "msg": parsed}
        line = json.dumps(rec) + "\n"
        self.stream.write(line)
        self.msgs += 1
        self.bytes += len(raw)
        self.seg_bytes += len(line)
        self.maybe_roll()

    def note_live(self, live, seq):
        if live is None:
            return
        if self.live is None:
            self.live = live
            self.health.log("live_flag_init", live=live, seq=seq)
            if live is False:
                self.live_false_since = time.time()
            return
        if live != self.live:
            if live is False:
                self.live_false_since = time.time()
                self.health.log("live_false_start", seq=seq)
            else:
                dur = None
                if self.live_false_since:
                    dur = round(time.time() - self.live_false_since, 1)
                self.health.log("live_false_end", seq=seq, duration_s=dur)
                self.live_false_since = None
            self.live = live

    def handle(self, parsed):
        mtype = parsed.get("type")
        self.by_type[mtype] = self.by_type.get(mtype, 0) + 1
        if mtype == "heartbeat":
            self.note_live(parsed.get("live"), parsed.get("seq"))
            self.health.log("heartbeat", live=parsed.get("live"),
                            seq=parsed.get("seq"), ts=parsed.get("ts"))
        elif mtype == "snapshot":
            sub = parsed.get("sub")
            st = self.snap.setdefault(sub, {"msgs": 0, "bytes": 0, "lines": 0})
            st["msgs"] += 1
            st["lines"] += len(parsed.get("lines") or [])
            self.note_live(parsed.get("live"), parsed.get("seq"))
            if parsed.get("done"):
                self.health.log("snapshot_done", sub=sub, msgs=st["msgs"],
                                lines=st["lines"], seq=parsed.get("seq"),
                                live=parsed.get("live"))
                self.snap[sub] = {"msgs": 0, "bytes": 0, "lines": 0}
        elif mtype == "update":
            self.note_live(parsed.get("live"), parsed.get("seq"))
        elif mtype == "resync":
            self.health.log("resync", seq=parsed.get("seq"))
            self.note_live(parsed.get("live"), parsed.get("seq"))
        elif mtype == "error":
            self.health.log("api_error", message=parsed.get("message"),
                            raw={k: v for k, v in parsed.items()
                                 if k != "type"})

    def write_state(self):
        state = {
            "ts": iso(),
            "started_utc": iso(datetime.fromtimestamp(self.started,
                                                      timezone.utc)),
            "msgs": self.msgs,
            "bytes": self.bytes,
            "by_type": self.by_type,
            "live": self.live,
            "live_false_active": self.live_false_since is not None,
        }
        tmp = STATE_PATH + ".tmp"
        with open(tmp, "w") as f:
            json.dump(state, f, indent=1)
        os.replace(tmp, STATE_PATH)

    async def run_one(self):
        headers = {"Authorization": "Bearer " + self.key}
        async with websockets.connect(
            WS_URL, additional_headers=headers, compression="deflate",
            max_size=None, ping_interval=None,
        ) as ws:
            self.health.log("connected")
            for sub in SUBS:
                await ws.send(json.dumps(sub))
                self.health.log("subscribe_sent", sub=sub["id"],
                                league=sub["league"])
            last_stats = time.time()
            async for raw in ws:
                if HARD_STOP_EPOCH and time.time() > HARD_STOP_EPOCH:
                    self.health.log("hard_stop_reached")
                    return True
                if isinstance(raw, bytes):
                    raw = raw.decode("utf-8", "replace")
                try:
                    parsed = json.loads(raw)
                except Exception:
                    self.health.log("unparseable_message", nbytes=len(raw))
                    continue
                self.bank(raw, parsed)
                self.handle(parsed)
                now = time.time()
                if now - last_stats >= 60:
                    last_stats = now
                    self.health.log(
                        "stats", msgs=self.msgs, bytes=self.bytes,
                        by_type=dict(self.by_type), live=self.live,
                        uptime_s=round(now - self.started))
                    self.write_state()
            self.health.log("socket_closed_clean")
            return False

    async def run(self):
        backoff = 1.0
        while True:
            if HARD_STOP_EPOCH and time.time() > HARD_STOP_EPOCH:
                self.health.log("hard_stop_reached")
                return 0
            try:
                done = await self.run_one()
                if done:
                    return 0
                self.health.log("disconnect", detail="clean close, reconnecting")
            except websockets.exceptions.ConnectionClosed as e:
                self.health.log("disconnect", detail="connection closed",
                                code=e.code, reason=e.reason)
            except Exception as e:  # noqa: BLE001 - log and reconnect
                self.health.log("disconnect",
                                detail=f"{type(e).__name__}: {e}")
            self.write_state()
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 60.0)
            self.health.log("reconnect_attempt", backoff_s=backoff)


def main():
    key = os.environ.get("BESTBOOK_KEY")
    if not key:
        print("BESTBOOK_KEY not in environment; refusing to start",
              file=sys.stderr)
        return 2
    rec = Recorder(key)
    rec.health.log("recorder_start", pid=os.getpid())
    try:
        rc = asyncio.run(rec.run())
    except KeyboardInterrupt:
        rec.health.log("recorder_stop", detail="keyboard interrupt")
        return 0
    rec.health.log("recorder_exit", rc=rc)
    rec.write_state()
    return rc


if __name__ == "__main__":
    sys.exit(main())
