# Rank 1 brief: typed zero-DOM stream parse + Price Canonical/Custom split (OPS-232, Neon RUL-20261226 ranks 1)

Luc authorized this lane Dec 26, 2026 23:56 CT. You (agy) are the code
hand. A coordinator verifies everything after you (full parity gates,
benchmarks); your own claims are not the verification. Read
`~/workspace/beezy/WITNESS-RUST-BUILD-2026-12-26.md` (including the
fix-pass addendum) and the Neon ruling at
`~/workspace/beezy/argon-rulings/RUL-20261226-rust-witness-improvements-neon.md`
(rank 1) before starting.

## Project and the one absolute rule

`~/workspace/beezy/bestbook-witness-rs/` — Rust port of the BestBook
witness, byte-identical to the Python reference. PARITY IS ABSOLUTE:
after your change, the 80-record gate and the full 12,744-record chain
(seg7455–seg7464) must produce tapes byte-identical to the Python
reference (all-league sha256 `18b35611238e72de…`). A faster build that
diverges is a failed build. If a design point below seems to conflict
with parity, parity wins and you flag it in your summary.

## What changes and why

Today every stream record is parsed into a full serde_json DOM
(`serde_json::from_slice::<serde_json::Value>` with preserve_order +
arbitrary_precision) and then walked by `Record::from_sj` /
`Msg::from_sj` / `Line::from_sj` / `Price::from_sj`, converting every
object into maps and every scalar through `from_sj_ref`. Rank 1
replaces that with a borrowed, typed parse: the record line is
deserialized ONCE into raw structures whose values are
`&'a RawValue` spans of the reusable line buffer; scalars are
classified from their raw token text by exactly the rules
`from_sj_ref` applies today; heap allocation happens only when a
line/price actually enters `BoardState` (i.e. during the existing
conversion into `Line`/`Price`/`Value`).

Spike-verified on this box: serde_json features `preserve_order`,
`arbitrary_precision`, and `raw_value` coexist; a pair-list
`Vec<(Cow<'a, str>, &'a RawValue)>` deserializes from a byte slice
with big-int tokens preserved verbatim; borrowed structs need manual
`impl<'a> Deserialize<'a>` impls (the derive's lifetime bounds do not
fit `&'a RawValue` fields).

## Design (follow it; deviations that risk parity are not yours to make)

### Cargo.toml
Add `"raw_value"` to the serde_json features. Nothing else changes;
no new dependencies in this rank.

### New module `src/raw.rs`
Borrowed shapes mirroring the current `from_sj` leniency EXACTLY:

- `RawRecord<'a>`: manual `Deserialize` (deserialize_any + visit_map;
  any non-map shape yields the default). Captures `recv_t`, `recv_utc`
  as `Option<&'a RawValue>`, `msg` as `RawMsg<'a>`; unknown keys are
  consumed with `IgnoredAny`. Duplicate keys: last wins (slot
  overwrite), matching the DOM's dict collapse.
- `RawMsg<'a>`: manual `Deserialize`, same leniency (non-map → all
  fields None, which converts to the current default `Msg`). Captures
  `type`, `live`, `seq` as `Option<&'a RawValue>`, and `removed`,
  `lines`, `prices`, `removed_prices` as `Option<&'a RawValue>`
  (converted in a second step, below — do NOT deserialize them as
  Vec directly: the current code silently ignores a non-array value
  for these fields, and a direct Vec deserialize would turn that
  into a whole-record parse failure).
- `RawPrice<'a>` / `RawLine<'a>`: an ordered pair list
  `Vec<(Cow<'a, str>, &'a RawValue)>` via a manual pair-list
  `Deserialize` (visit_map + next_entry). Used for stream records
  AND for the elements of a line's `prices` array.

### Scalar classification (`src/value.rs`, new function)
`pub fn scalar_from_raw(raw: &serde_json::value::RawValue) -> Value`
classifying the raw token text EXACTLY as `from_sj_ref` classifies a
serde_json::Value today:
- starts with `"` → `serde_json::from_str::<Cow<'_, str>>(raw.get())`
  → `Value::Str(Rc::from(cow.as_ref()))` (on the practically
  impossible parse error, fall back to the DOM path below);
- `true`/`false` → Bool; `null` → Null;
- otherwise a number token: contains `.`/`e`/`E` →
  `Value::Float(tok.parse::<f64>().unwrap_or(f64::NAN))`; token
  `"-0"` → `Value::Int("0")`; else `Value::Int(tok.to_string())`;
- starts with `[` or `{` → rare path: `serde_json::from_str::
  <serde_json::Value>(raw.get())` then `from_sj_ref` (non-scalar
  known fields like a `player` object or an array `fee`, extra-key
  values). If that parse somehow fails, produce `Value::Null` and
  count it via the nonstandard counter hook (see below) rather than
  panicking — this cannot happen for input the outer parse accepted.

### Conversion (`src/model.rs`)
- `Price::from_raw(pairs: &[(Cow<str>, &RawValue)]) -> Rc<Price>` and
  `Line::from_raw(...)`, `Msg::from_raw(...)`, `Record::from_raw(...)`
  producing the same `Price`/`Line`/`Msg`/`Record` values the
  `from_sj` family produces today.
- Duplicate-key collapse for price/line pair lists (Python dict
  semantics, what the serde Map does today): iterate in order; a
  repeated key REPLACES the earlier pair's value at its first
  position. Canonicality and key-order lists are judged on the
  collapsed list.
- Second-step conversions in `Msg::from_raw`: for `removed`, if the
  raw text starts with `[`, parse `Vec<&RawValue>` from it and map
  `scalar_from_raw`; otherwise treat as absent. For `lines` /
  `prices` / `removed_prices`: if the raw text starts with `[`,
  parse `Vec<RawLine>` / `Vec<RawPrice>` from it and convert each
  element; otherwise treat as absent. A line's `prices` field gets
  the same treatment inside `Line::from_raw`.
- Shape failures inside an array (a non-object price or line element)
  must reproduce the current loud panics, with the same messages the
  code uses today: non-object price →
  `panic!("non-object price in stream record (CPython AttributeError case)")`;
  non-object line →
  `panic!("non-object line in stream record (CPython TypeError case)")`.
  (The pair-list deserializer errors on a non-map element; translate
  that error into these panics at the conversion site.)

### Price Canonical/Custom split (replaces the key-order descriptor)
This is the ruling's rank-1 companion change, replacing
`PriceCache::{Canonical, OrderedKeys}`:

- Build every price from its collapsed pair list (both `from_raw`
  and the existing `from_sj`, which the board-cache load still uses:
  refactor so both feed ONE constructor from `(key, Value)` pairs —
  `from_sj` gets its pairs via `from_sj_ref` per value, in map
  order).
- If the collapsed keys are EXACTLY the 10 known keys in canonical
  order (american, book, book_ts, decimal, fee, line, prob, side,
  since, size) → `PriceRepr::Canonical`: retain only the 10 typed
  fields; NO pair list, NO formatted text before the first save.
- Otherwise → `PriceRepr::Custom(Box<CustomPrice>)` with
  `CustomPrice { pairs: Vec<(Rc<str>, Value)>, text: RefCell<Option<Rc<str>>> }`
  holding the FULL collapsed pair list (known and extra keys, source
  order, explicit nulls). Typed fields are extracted from the pairs
  exactly as today (missing → Null).
- `write_cache_text`: Canonical formats from the typed fields in
  canonical order (the existing `format_ordered` path) and memoizes
  the text (keep an equivalent of the current memoization: after the
  first save the text is retained and reused; the existing tests'
  memoization/pointer-stability expectations must hold in spirit —
  adapt the two test helpers `is_cache_memoized` / `cache_text_ptr`
  to the new shape). Custom formats by `py_dumps` of
  `Value::Object(pairs)` (keys as Strings) on first use and memoizes
  in its text cell.
- Delete the `OrderedKeys` variant and the `order`/`count`
  bookkeeping in `Price::from_sj`. `PRICE_KEY_PAIRS` and
  `field_by_idx` stay (canonical formatting still uses them).
- The four existing price tests must pass with their EXPECTED TEXT
  unchanged: canonical lazy+memoized; reordered/subset text
  byte-identical (now via Custom); non-scalar known fields
  byte-identical; extra-key fallback byte-identical. Update variant
  assertions to the new enum; do not weaken the text assertions.

### Parse entry (`src/main.rs`)
- `parse_line` becomes: `serde_json::from_slice::<RawRecord>(line)`
  → `Record::from_raw`. On `Err`, keep returning None (skipped_parse
  accounting unchanged) PLUS the counter below.
- Hoist the line buffer out of the per-record loop in `run_replay`
  and `Follower::poll`: one reusable `Vec<u8>`, `clear()`ed per
  record (`read_until` appends). The borrowed parse is safe here
  because each `Record` is fully processed (owned Values/Rcs only)
  before the next record is read.
- Non-standard token counter (the ruling's one cheap guard): on a
  parse error, scan the raw line for bare `NaN` / `Infinity` /
  `-Infinity` tokens OUTSIDE strings (track in-string and escape
  state byte by byte; a token boundary is a non-token byte). If
  found: increment a process-wide counter (a `static AtomicU64` in
  main.rs is fine) and `eprintln!` a loud line
  `NONSTANDARD_TOKEN_SKIP: count=<n> (record skipped; Python would have processed it)`.
  Add `"nonstandard_skips": <n>` to the replay summary JSON and to
  the follow mode's state.json. The scan runs ONLY on parse failure;
  the happy path pays nothing.

## Hard scope limits (binding, from the ruling's do-not-touch list)
- Do NOT change `py_dumps`, `fmt_f64`, `escape_json_string`, or any
  formatting rule in value.rs. `scalar_from_raw` is additive only.
- Do NOT touch `src/witness.rs` logic or `src/board_cache.rs`
  (they must merely keep compiling; `line_cache_text` calls
  `Price::write_cache_text`, whose signature does not change).
- No multithreading, no rayon, no new dependencies, no main.rs mode
  or CLI changes beyond parse_line / buffer reuse / the counter.
- Keep `Line::from_sj` and `Price::from_sj` working (board-cache
  load uses them until rank 3). `Record::from_sj` / `Msg::from_sj`
  may be left in place unused (dead-code warnings are acceptable)
  or removed — your choice; say which in your summary.

## Smoke checks you run yourself before handing back
```
cd ~/workspace/beezy/bestbook-witness-rs
~/.cargo/bin/cargo build --release && ~/.cargo/bin/cargo test --release
./target/release/bestbook-witness-rs replay \
  --mapping reference/bestbook_mapping.json \
  --out-all /tmp/r1_80_all.jsonl --out-nba /tmp/r1_80_nba.jsonl \
  --max-records 80 -- \
  ~/workspace/beezy/bestbook-eval/bestbook_stream_seg7455.jsonl.gz
cmp /tmp/r1_80_all.jsonl shadow/gate80/py/books.jsonl
cmp /tmp/r1_80_nba.jsonl shadow/gate80/py/books_nba.jsonl
./target/release/bestbook-witness-rs replay \
  --mapping reference/bestbook_mapping.json \
  --out-all /tmp/r1_300_all.jsonl --out-nba /tmp/r1_300_nba.jsonl \
  --max-records 300 -- \
  ~/workspace/beezy/bestbook-eval/bestbook_stream_seg7455.jsonl.gz
```
The 80-record outputs must byte-match the Python reference outputs.
Report the 300-record run's `cpu_s` (pre-rank baseline on this box:
2.45; the fix-pass build measured 2.40).

## Deliverable from you
A short summary: files changed and the mechanism as built; how the
Canonical/Custom constructor is shared between from_sj and from_raw;
what happened to Record::from_sj / Msg::from_sj; test count; your
smoke numbers (gate result, 300-record cpu_s). The coordinator then
re-runs the full verification independently (gate, 3-segment bench,
full chain hash, cache round-trip).
