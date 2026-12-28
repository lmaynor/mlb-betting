# Rank 2 brief: string interning for book/side (OPS-232, Neon RUL-20261226 rank 2, scoped to this codebase)

Luc authorized this lane Dec 26, 2026 23:56 CT. You (agy) are the code
hand. A coordinator verifies everything after you (full parity gates,
benchmarks); your own claims are not the verification. Rank 1 (typed
zero-DOM parse + Price Canonical/Custom) has landed and is verified:
full chain byte-identical (sha256 `18b35611238e72de…`), 18/18 tests,
3-segment dedicated run 39.4 CPU-s (20.5 MB/s per core).

## Scoping note (read first — this rank is deliberately narrower than the ruling's letter)

The ruling's rank 2 assumed owned `String`s per price and std
SipHash maps. THIS codebase already differs, and the coordinator has
verified it: every hot-path map already uses the FxHash builders
(`FxHashMap` / `FxIndexMap` / `FxHashSet` in `src/value.rs`; check
`BoardState.lines`, the `_pidx` index, and every map/set in
`src/witness.rs`), and price/line strings are already `Rc<str>`
(one allocation, refcount clones). Do NOT redo either. What remains
of rank 2 here, and the whole of this brief:

1. **Intern `book` and `side` strings at `Price` construction.**
   Every price object created anywhere (stream updates create them
   constantly; most are transient) currently allocates a fresh
   `Rc<str>` for its book and its side, even though the live
   vocabulary is ~40 books and essentially 2 sides. Canonicalize
   both through a small interner so repeat values share one
   allocation.
2. **`main.rs` `tape_files`**: swap the one remaining std
   `HashMap` for `FxHashMap` (cold path; completeness only).

Explicitly OUT of scope: a `Side` enum replacing `Price.side` (the
`Value` stays the single source of truth for emit/`py_eq`/`PyKey`;
the enum's remaining win here is not worth the parity surface), line
id / event interning (unbounded vocabulary over a long follow run),
any change to `Value`, `PyKey`, hashing, or map types elsewhere.

## Design

- In `src/value.rs`, add:
  ```rust
  pub fn intern_str(s: &str) -> Rc<str>
  pub fn intern_value_str(v: Value) -> Value
  ```
  backed by a `thread_local!` `RefCell<FxHashMap<Rc<str>, Rc<str>>>`
  (the witness is single-threaded; maps in this codebase are
  internal-only, so FxHash is fine). Lookup by `&str` via
  `Borrow<str>` on `Rc<str>` keys; on miss, allocate `Rc::from(s)`,
  insert, return a clone. `intern_value_str` maps `Value::Str(rc)`
  → `Value::Str(intern_str(&rc))` and passes every other variant
  through unchanged.
- In `src/model.rs`, apply `intern_value_str` to the `book` and
  `side` fields at the END of both `Price` construction paths:
  the shared `Price::from_collapsed_kv` (covers `from_sj` and the
  non-fast `from_raw`) and the `Price::from_raw` canonical fast
  path. Two call sites per path at most; no other field is
  interned. (Board-cache load flows through `from_sj`, so loaded
  prices intern too — consistent.)
- The interner is process-global per thread and never evicts; the
  vocabulary is closed (books + sides), so growth is bounded by
  the feed's book list. Say so in a comment.
- `src/main.rs`: `tape_files`'s `std::collections::HashMap` →
  `crate::value::FxHashMap`. Nothing else in main.rs.

## Parity constraints (absolute)
- Interning changes allocation identity only, never content:
  `py_eq`, `PyKey`, `py_dumps`, cache text, and emitted rows must
  be byte-identical. The full chain must still hash to
  `18b35611238e72de…` and the 80-record gate must still pass.
- No changes to `py_dumps` / `fmt_f64` / `escape_json_string` /
  number classification. No multithreading. No new dependencies.
- `src/witness.rs` and `src/board_cache.rs` are not touched.

## Tests
- Add a unit test: interning the same string twice returns
  pointer-identical `Rc<str>` (`Rc::ptr_eq`), different strings
  return different pointers with equal content preserved, and
  `intern_value_str` passes non-string values through untouched.
- All 18 existing tests keep passing.

## Smoke checks you run yourself
```
cd ~/workspace/beezy/bestbook-witness-rs
~/.cargo/bin/cargo build --release && ~/.cargo/bin/cargo test --release
./target/release/bestbook-witness-rs replay \
  --mapping reference/bestbook_mapping.json \
  --out-all /tmp/r2_80_all.jsonl --out-nba /tmp/r2_80_nba.jsonl \
  --max-records 80 -- \
  ~/workspace/beezy/bestbook-eval/bestbook_stream_seg7455.jsonl.gz
cmp /tmp/r2_80_all.jsonl shadow/gate80/py/books.jsonl
cmp /tmp/r2_80_nba.jsonl shadow/gate80/py/books_nba.jsonl
./target/release/bestbook-witness-rs replay \
  --mapping reference/bestbook_mapping.json \
  --out-all /tmp/r2_300_all.jsonl --out-nba /tmp/r2_300_nba.jsonl \
  --max-records 300 -- \
  ~/workspace/beezy/bestbook-eval/bestbook_stream_seg7455.jsonl.gz
```
Report the 300-record `cpu_s` (rank-1 verified figure on this box:
1.39). The coordinator then re-runs gate, 3-segment bench, and the
full chain hash independently.

## Deliverable from you
A short summary: files changed, the interner shape and call sites,
test count, your smoke numbers. If you find the interning cannot
pay for its own lookup cost in some path, say so plainly rather
than forcing it.
