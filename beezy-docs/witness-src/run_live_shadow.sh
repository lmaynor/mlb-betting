#!/usr/bin/env bash
# Live-shadow runner: starts the Python reference witness and the
# Rust witness side by side on the LIVE BestBook stream, both from
# the same position with empty boards, plus a continuous byte-diff
# watcher. Everything writes under shadow/live-<stamp>/ — the live
# witness, its state, the recorder, and all guards are untouched.
#
# Usage:
#   ./run_live_shadow.sh           # start a new shadow run
#   ./run_live_shadow.sh stop DIR  # stop the run in DIR
#
# The run is designed to sit for days: both followers poll every
# 2s, reload the mapping at most hourly (the live system's own
# machinery maintains the mapping file), and the differ appends a
# status line to diff.log every 10s and writes diff_status.json.
set -euo pipefail

PROJ="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BASE="$HOME/workspace/beezy/bestbook-eval"
BIN="$PROJ/target/release/bestbook-witness-rs"

if [[ "${1:-}" == "stop" ]]; then
    DIR="${2:?usage: run_live_shadow.sh stop DIR}"
    for f in "$DIR"/*.pid; do
        [[ -e "$f" ]] || continue
        kill "$(cat "$f")" 2>/dev/null || true
        echo "stopped $(basename "$f" .pid) (pid $(cat "$f"))"
        rm -f "$f"
    done
    exit 0
fi

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
DIR="$PROJ/shadow/live-$STAMP"
mkdir -p "$DIR/py" "$DIR/rs"
echo "shadow dir: $DIR"

# Shared start position: current end of the live file. Computed
# with the live bestbook_query (import only; writes nothing).
POS="$(cd "$BASE" && python3 -c "
import json, os
import bestbook_query as bq
files = bq.tape_files()
pos = {'key': 'LIVE',
       'offset': os.path.getsize(bq.STREAM_PATH),
       'records': 0,
       'live_seg': bq._next_seg_key(files)}
print(json.dumps(pos))
")"
echo "start pos: $POS"

nohup python3 "$PROJ/py_shadow.py" \
    --mapping "$BASE/bestbook_mapping.json" \
    --stream-dir "$BASE" \
    --out-all "$DIR/py/books.jsonl" \
    --out-nba "$DIR/py/books_nba.jsonl" \
    --workdir "$DIR/py" \
    --pos-json "$POS" \
    > "$DIR/py.log" 2>&1 &
echo $! > "$DIR/py.pid"

nohup "$BIN" follow \
    --stream-dir "$BASE" \
    --shadow-dir "$DIR/rs" \
    --mapping "$BASE/bestbook_mapping.json" \
    --pos-json "$POS" \
    > "$DIR/rs.log" 2>&1 &
echo $! > "$DIR/rs.pid"

nohup python3 "$PROJ/diff_shadow.py" --watch --interval 10 \
    --status "$DIR/diff_status.json" \
    "$DIR/py/books.jsonl" "$DIR/rs/bestbook_books.jsonl" \
    > "$DIR/diff.log" 2>&1 &
echo $! > "$DIR/diff.pid"

echo "launched: py=$(cat "$DIR/py.pid") rs=$(cat "$DIR/rs.pid") diff=$(cat "$DIR/diff.pid")"
echo "watch:    tail -f $DIR/diff.log ; cat $DIR/diff_status.json"
echo "stop:     $0 stop $DIR"
