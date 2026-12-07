"""Shared machinery for the OPS-62 integrity guards (Dec 6, 2026).

Each guard is a deterministic checker in the OPS-56 pattern: it
evaluates its invariants against production state, prints nothing on
a healthy pass, and prints ALERT: (Tier 1) / PAGE: (Tier 2) lines on
trips. The hook wrapper in ~/hooks/scripts greps those prefixes and
wakes the agent only when one appears.

Escalation state lives beside this package (integrity-layer/state):
per-guard JSON with consecutive-trip counters per check key, plus
high-water marks for the append-only banks. A trip prints ALERT on
its first consecutive occurrence and PAGE once the check's
page_after threshold is reached (or immediately when page=True,
the 0-strike checks). A clean evaluation of a check resets its
counter. --dry-run evaluates without persisting state and without
side effects (no withhold markers).
"""
from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone

BEEZY = os.path.expanduser("~/workspace/beezy")
DEFAULT_STATE_DIR = os.path.join(BEEZY, "integrity-layer", "state")


def iso(epoch: float | None = None) -> str:
    return datetime.fromtimestamp(
        time.time() if epoch is None else epoch, timezone.utc).isoformat()


class Guard:
    def __init__(self, name: str, state_dir: str | None = None,
                 now: float | None = None, dry_run: bool = False):
        self.name = name
        self.now = time.time() if now is None else now
        self.dry_run = dry_run
        self.state_dir = state_dir or DEFAULT_STATE_DIR
        self.state_path = os.path.join(
            self.state_dir, f"{name}_state.json")
        self.state = self._load()
        self.trips: list[dict] = []
        self._seen_keys: set[str] = set()
        self._cleaned_keys: set[str] = set()

    def _load(self) -> dict:
        try:
            with open(self.state_path) as f:
                s = json.load(f)
            if isinstance(s, dict):
                s.setdefault("trips", {})
                return s
        except Exception:
            pass
        return {"trips": {}}

    def save(self) -> None:
        if self.dry_run:
            return
        os.makedirs(self.state_dir, exist_ok=True)
        # reset counters only for checks explicitly evaluated clean
        # this run (checks on other cadences keep their counters)
        for key in self._cleaned_keys:
            if key in self.state["trips"]:
                self.state["trips"][key] = {
                    "consecutive": 0,
                    "last_ts": self.state["trips"][key].get("last_ts")}
        self.state["updated_utc"] = iso(self.now)
        tmp = self.state_path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(self.state, f, indent=1)
        os.replace(tmp, self.state_path)

    def trip(self, key: str, msg: str, page: bool = False,
             page_after: int = 2) -> None:
        """Record a check failure for this run and print its line.
        page=True pages immediately (0-strike); otherwise the trip
        pages once it has fired page_after runs in a row."""
        self._seen_keys.add(key)
        prev = self.state["trips"].get(key, {})
        n = int(prev.get("consecutive", 0)) + 1
        if not self.dry_run:
            self.state["trips"][key] = {
                "consecutive": n, "last_ts": self.now}
        is_page = page or n >= page_after
        line = (f"PAGE: [{self.name}] {msg} (consecutive trips: {n})"
                if is_page else f"ALERT: [{self.name}] {msg}")
        print(line, flush=True)
        self.trips.append({"key": key, "msg": msg, "page": is_page,
                           "consecutive": n})

    def clean(self, key: str) -> None:
        """Mark a check as evaluated-and-healthy this run."""
        self._seen_keys.add(key)
        self._cleaned_keys.add(key)

    # -- high-water marks (INV-09) --
    def hwm(self, bank: str) -> dict | None:
        return (self.state.get("hwm") or {}).get(bank)

    def set_hwm(self, bank: str, *, bytes_: int, rows: int) -> None:
        self.state.setdefault("hwm", {})[bank] = {
            "bytes": bytes_, "rows": rows, "ts": self.now}

    def blocked_banks(self) -> list[str]:
        return list(self.state.get("blocked") or [])

    def set_blocked(self, bank: str, blocked: bool) -> None:
        cur = set(self.state.get("blocked") or [])
        if blocked:
            cur.add(bank)
        else:
            cur.discard(bank)
        self.state["blocked"] = sorted(cur)


def count_lines(path: str) -> int:
    """Newline count of a (possibly large) file, streamed."""
    n = 0
    with open(path, "rb") as f:
        while True:
            chunk = f.read(8 * 1024 * 1024)
            if not chunk:
                return n
            n += chunk.count(b"\n")


def last_line_parses(path: str, tail_bytes: int = 131072) -> bool:
    """INV-10 primitive: file ends with a newline and its last
    non-empty line parses as JSON."""
    size = os.path.getsize(path)
    if size == 0:
        return True
    with open(path, "rb") as f:
        f.seek(max(0, size - tail_bytes))
        data = f.read()
    if not data.endswith(b"\n"):
        return False
    lines = [ln for ln in data.split(b"\n") if ln.strip()]
    if not lines:
        return True
    try:
        json.loads(lines[-1])
        return True
    except Exception:
        return False
