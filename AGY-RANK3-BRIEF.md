# Rank 3 brief: streaming typed board-cache load (OPS-232, Neon RUL-20261226 rank 3)

Luc authorized this lane Dec 26, 2026 23:56 CT. You (agy) are the code
hand. A coordinator verifies everything after you; your own claims
are not the verification. Ranks 1 and 2 have landed and are verified
(full chain byte-identical, sha256 `18b35611238e72de…`).

## What changes and why

`src/board_cache.rs::load_board_cache` currently reads the entire
~210 MB cache file into a `Vec<u8>` (`std::fs::read`), span-scans the
root and lines objects (`object_entries` / `scan_value` /
`scan_string` / `skip_ws`), and parses each line object out of its
byte span. The file buffer plus span tables are pure overhead: the
load peaks at ~980 MB RSS, most of it the board itself, but ~210 MB
is the retained file bytes. Rank 3 replaces the load with a
streaming parse that discards input as it reads: a
`BufReader` (1 MB) over the file feeding `serde_json`'s
reader-based deserializer, root entries consumed one at a time,
each line object deserialized on its own and converted with the
existing `Line::from_sj`, inserted into `BoardState` as it arrives.

The save side already meets the ruling (it streams through a 1 MB
`BufWriter`); do NOT touch `save_board_cache`.

## Design (follow it)

Keep the signature `pub fn load_board_cache(path: &Path,
tape_keys: &[String]) -> LoadOutcome` and the `LoadOutcome` enum
exactly as they are. Keep the metadata + age check
(`BOARD_CACHE_MAX_AGE_S`) first, unchanged, before any parsing.

Streaming pass, one pass over the root object with a custom
`Visitor` on `serde_json::Deserializer::from_reader`:

- Root value is not an object → `Ignored("parse: root is not an
  object")`.
- `"pos"` entry: deserialize its value as `serde_json::Value`
  (small), convert with `from_sj`, and validate exactly as today:
  it must be an object whose `"key"` is a string, else
  `Ignored("cache missing lines/pos")`. If a second `"pos"` entry
  appears, the later one wins (today's span loop also ends with
  the last span).
- `"lines"` entry:
  - If a pos has been seen and it is INVALID (rotated segment:
    key != "LIVE" and not in `tape_keys`) → return
    `Ignored(format!("cache segment {key} rotated away"))`
    immediately, without consuming the lines value (today's code
    likewise never parses lines in that case; the reader is simply
    dropped). NOTE, a documented and accepted deviation: today's
    span code applies last-wins across the whole file before
    deciding, so on a hypothetical file with duplicate root
    `"pos"` keys where an early pos is rotated and a later one is
    valid, today would load and this will not. Both writers of
    this format (Python `save_cache`, this crate's save) emit each
    root key exactly once, so the shape cannot occur; do not add
    machinery for it, but DO note the deviation in your summary.
  - If no pos has been seen yet (foreign key order): stream the
    lines into the state anyway and decide at the end (discard
    and return the appropriate `Ignored` if the final pos is
    missing/invalid/rotated).
  - Otherwise stream the entries: the value must be an object,
    else `Ignored("parse: lines is not an object")`. For each
    entry, deserialize the line value as `serde_json::Value` and
    convert with `Line::from_sj`, inserting
    `PyKey::Str(Rc::from(key))` in arrival order (a repeated line
    key overwrites, keeping first position — `IndexMap::insert`
    semantics, same as today). A line value that fails to
    deserialize → `Ignored(format!("parse: line {key}: {err}"))`.
- Any other root key → consume with `IgnoredAny`.
- End of the root object: if pos or lines was never seen →
  `Ignored("cache missing lines/pos")`. If lines were loaded but
  the final pos is invalid → the matching `Ignored` above.
- On success → `LoadOutcome::Loaded(state, pos)` with the pos
  `Value` built from the pos entry exactly as today.

Delete `object_entries`, `scan_value`, `scan_string`, `skip_ws`
if nothing else uses them. Keep `iso_utc`, `line_cache_text`,
`SaveStats`, and both unit tests in the module passing (the
`line_cache_text` tests exercise save-side splicing and must not
change behavior).

## Parity constraints (absolute)
- The round trip must stay byte-identical: `cache --load SNAP
  --save OUT` on the coordinator's 210 MB snapshot must produce a
  file whose `"lines"` section and `"pos"` section are
  byte-identical to the snapshot (only `built_utc` and `seq`
  differ, the documented fresh-witness diffs).
- `load_board_cache` outcomes on every real cache shape (valid,
  missing file, stale, rotated pos, malformed) must match today's
  outcomes; the one documented duplicate-pos deviation above is
  the only exception.
- No changes to `save_board_cache`, `Line::from_sj`,
  `Price::from_sj`, `py_dumps`, or anything outside
  `src/board_cache.rs`. No new dependencies. No multithreading.

## Smoke checks you run yourself
```
cd ~/workspace/beezy/bestbook-witness-rs
~/.cargo/bin/cargo build --release && ~/.cargo/bin/cargo test --release
cp ~/workspace/beezy/bestbook-eval/bestbook_state_cache.json /tmp/r3_snap.json
./target/release/bestbook-witness-rs cache --load /tmp/r3_snap.json \
  --save /tmp/r3_saved.json --stream-dir ~/workspace/beezy/bestbook-eval
python3 - <<'EOF'
def lines_section(p):
    d = open(p, 'rb').read()
    return d[d.index(b'"lines": '):-1]
def pos_section(p):
    d = open(p, 'rb').read()
    return d[:d.index(b', "live": ')]
assert lines_section('/tmp/r3_snap.json') == lines_section('/tmp/r3_saved.json'), "lines differ"
assert pos_section('/tmp/r3_snap.json') == pos_section('/tmp/r3_saved.json'), "pos differs"
print("ROUND-TRIP OK")
EOF
```
(The snapshot copy is a point-in-time live cache; if its pos
segment has rotated by the time you run, the load will correctly
return the rotated-away outcome instead — in that case make your
own snapshot differently: run the load against
`shadow/cachetest/saved.json` (a complete cache file this project
wrote earlier) with `--save` and compare its sections the same
way, and say which file you used.)

## Deliverable from you
A short summary: the streaming shape as built, what happened to
the span scanner, the round-trip result and which cache file you
proved it on, your load/save wall times from the cache-mode JSON,
test count, and the duplicate-pos deviation noted explicitly. The
coordinator then re-runs the round trip and the load benchmarks
(load wall/CPU/RSS, first-save wall/CPU) independently, plus the
chain parity gate.
