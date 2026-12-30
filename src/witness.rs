//! Port of bestbook_witness.Witness: mapping-backed stamping
//! (game / ev / tk), the snapshot/update candidate diff, resync
//! flushes, and emit_price with its exact row layout.

use std::cell::RefCell;
use std::fs::{File, Permissions};
use std::io::{BufWriter, Write};
use std::os::unix::fs::{OpenOptionsExt, PermissionsExt};
use std::path::{Path, PathBuf};
use std::rc::Rc;
use std::time::{Duration, Instant, SystemTime};

use crate::board_cache::roll_stamp_utc;
use crate::model::{
    price_identity_eq, with_index, BoardState, Line, Msg, Price, Record,
};
use crate::value::{
    escape_json_string, py_dumps, py_eq, FxHashMap, FxHashSet, FxIndexMap, PyKey, Value,
};

/// Default tape segment roll ceiling: 2 GiB (non-negotiable production ceiling).
pub const DEFAULT_ROLL_BYTES: u64 = 2 * 1024 * 1024 * 1024;
/// Safety margin subtracted from `roll_limit` when `roll_limit > ROLL_RESERVE_BYTES`.
pub const ROLL_RESERVE_BYTES: u64 = 4 * 1024 * 1024;

/// Compute the effective segment size limit before rolling.
/// For limits larger than 4 MiB, subtracts the 4 MiB reserve margin.
/// Smaller limits (used only in tests) apply as-is so small roll thresholds work.
pub fn effective_roll_limit(roll_limit: u64) -> u64 {
    if roll_limit > ROLL_RESERVE_BYTES {
        roll_limit - ROLL_RESERVE_BYTES
    } else {
        roll_limit
    }
}

/// Resolve the canonical target path for a tape path that may be a symlink.
/// When rolling, we rename/recreate this target while writes continue through
/// the original path.
pub fn resolve_tape_target(path: &Path) -> PathBuf {
    if let Ok(canon) = std::fs::canonicalize(path) {
        return canon;
    }
    if let Ok(meta) = std::fs::symlink_metadata(path) {
        if meta.file_type().is_symlink() {
            if let Ok(link) = std::fs::read_link(path) {
                let abs = if link.is_absolute() {
                    link
                } else {
                    path.parent().unwrap_or(Path::new(".")).join(link)
                };
                if let Some(parent) = abs.parent() {
                    if let Ok(cp) = std::fs::canonicalize(parent) {
                        if let Some(name) = abs.file_name() {
                            return cp.join(name);
                        }
                    }
                }
                return abs;
            }
        }
    }
    if let Some(parent) = path.parent() {
        let p = if parent.as_os_str().is_empty() {
            Path::new(".")
        } else {
            parent
        };
        if let Ok(cp) = std::fs::canonicalize(p) {
            if let Some(name) = path.file_name() {
                return cp.join(name);
            }
        }
    }
    path.to_path_buf()
}

fn open_tape_file(path: &Path, append: bool) -> std::io::Result<File> {
    let mut opts = std::fs::OpenOptions::new();
    opts.create(true).write(true).mode(0o660);
    if append {
        opts.append(true);
    } else {
        opts.truncate(true);
    }
    opts.open(path)
}

fn next_rotated_path(target: &Path, now: SystemTime) -> PathBuf {
    let base = target.as_os_str().to_string_lossy();
    let mut ts = now;
    loop {
        let stamp = roll_stamp_utc(ts);
        let candidate = PathBuf::from(format!("{base}.{stamp}.jsonl"));
        if !candidate.exists() {
            return candidate;
        }
        ts += Duration::from_secs(1);
    }
}

pub struct RollingTape {
    orig_path: PathBuf,
    target_path: PathBuf,
    writer: Option<BufWriter<File>>,
    pub current_bytes: u64,
    pub roll_limit: u64,
    pub effective_limit: u64,
    pub rolls: u64,
    pub max_roll_pause_ms: f64,
    label: &'static str,
}

impl RollingTape {
    pub fn open(
        orig_path: impl Into<PathBuf>,
        append: bool,
        roll_limit: u64,
        label: &'static str,
    ) -> std::io::Result<Self> {
        let orig_path = orig_path.into();
        let file = open_tape_file(&orig_path, append)?;
        let current_bytes = if append { file.metadata()?.len() } else { 0 };
        let target_path = resolve_tape_target(&orig_path);
        Ok(Self {
            orig_path,
            target_path,
            writer: Some(BufWriter::with_capacity(1024 * 1024, file)),
            current_bytes,
            roll_limit,
            effective_limit: effective_roll_limit(roll_limit),
            rolls: 0,
            max_roll_pause_ms: 0.0,
            label,
        })
    }

    /// Roll the current segment: flush, close, rename target to
    /// `<target>.<UTC %Y%m%dT%H%M%SZ>.jsonl`, recreate target with mode 0660,
    /// reopen through `orig_path` for subsequent writes.
    pub fn roll(&mut self) -> std::io::Result<()> {
        let t0 = Instant::now();
        if let Some(mut w) = self.writer.take() {
            flush_tape(&mut w, self.label);
            drop(w);
        }
        let rolled = next_rotated_path(&self.target_path, SystemTime::now());
        std::fs::rename(&self.target_path, &rolled)?;
        // Recreate target explicitly with 0660 (including chmod to overcome umask).
        {
            let fresh = std::fs::OpenOptions::new()
                .create(true)
                .truncate(true)
                .write(true)
                .mode(0o660)
                .open(&self.target_path)?;
            let _ = std::fs::set_permissions(&self.target_path, Permissions::from_mode(0o660));
            drop(fresh);
        }
        let reopened = open_tape_file(&self.orig_path, true)?;
        self.writer = Some(BufWriter::with_capacity(1024 * 1024, reopened));
        self.current_bytes = 0;
        self.rolls += 1;
        let pause_ms = t0.elapsed().as_secs_f64() * 1000.0;
        if pause_ms > self.max_roll_pause_ms {
            self.max_roll_pause_ms = pause_ms;
        }
        Ok(())
    }

    pub fn write_row(&mut self, bytes: &[u8]) {
        if self.effective_limit > 0
            && self.current_bytes > 0
            && self.current_bytes.saturating_add(bytes.len() as u64) > self.effective_limit
        {
            if let Err(e) = self.roll() {
                panic!("{} roll failed: {e}", self.label);
            }
        }
        if let Some(w) = self.writer.as_mut() {
            write_tape(w, bytes, self.label);
            self.current_bytes = self.current_bytes.saturating_add(bytes.len() as u64);
        }
    }

    pub fn flush(&mut self) {
        if let Some(w) = self.writer.as_mut() {
            flush_tape(w, self.label);
        }
    }
}

// Team-abbreviation alias groups, copied in source order from
// bestbook_query.ALIASES (iteration order matters if a code were
// ever a variant of two canonicals).
const ALIASES: &[(&str, &[(&str, &[&str])])] = &[
    (
        "nfl",
        &[
            ("WAS", &["WSH"]),
            ("LV", &["OAK"]),
            ("LAR", &["LA"]),
            ("JAX", &["JAC"]),
        ],
    ),
    (
        "nba",
        &[
            ("GSW", &["GS"]),
            ("NYK", &["NY"]),
            ("NOP", &["NO"]),
            ("SAS", &["SA"]),
            ("UTA", &["UTAH"]),
            ("WAS", &["WSH"]),
        ],
    ),
    (
        "nhl",
        &[
            ("UTA", &["ARI"]),
            ("LA", &["LAK"]),
            ("NJ", &["NJD"]),
            ("SJ", &["SJS"]),
        ],
    ),
];

// bestbook_query.DESK_ALIASES, source order.
const DESK_ALIASES: &[(&str, &[(&str, &str)])] = &[
    (
        "nba",
        &[
            ("GSW", "GS"),
            ("NYK", "NY"),
            ("NOP", "NO"),
            ("SAS", "SA"),
            ("UTA", "UTAH"),
            ("WAS", "WSH"),
        ],
    ),
    ("nfl", &[("WAS", "WSH")]),
    ("nhl", &[]),
];

/// bestbook_query._norm: normalize a team code to canonical form.
fn norm(league: &Value, code: &Value) -> Value {
    if !code.py_truthy() {
        return code.clone();
    }
    let (league_s, code_s) = match (league, code) {
        (Value::Str(l), Value::Str(c)) => (l.as_ref(), c.as_ref()),
        _ => return code.clone(),
    };
    for (l, table) in ALIASES {
        if *l == league_s {
            for (canon, variants) in *table {
                if code_s == *canon || variants.contains(&code_s) {
                    return Value::str_of(canon);
                }
            }
        }
    }
    code.clone()
}

/// bestbook_query._desk: canonical code -> desk (ESPN) form.
fn desk(league: &str, canon: &Value) -> Value {
    if !canon.py_truthy() {
        return canon.clone();
    }
    if let Value::Str(c) = canon {
        for (l, table) in DESK_ALIASES {
            if *l == league {
                for (from, to) in *table {
                    if c.as_ref() == *from {
                        return Value::str_of(to);
                    }
                }
            }
        }
    }
    canon.clone()
}

/// bestbook_witness.parse_game_code: desk game code parsed from a
/// BestBook event id of shape league:YYYY-MM-DD-AWAY-HOME.
fn parse_game_code(bb_event: &str) -> Option<String> {
    let s = bb_event.trim();
    let (league, rest) = s.split_once(':')?;
    if league.is_empty() || !league.bytes().all(|b| b.is_ascii_lowercase()) {
        return None;
    }
    // rest = \d{4}-\d{2}-\d{2}-AWAY-HOME
    let rb = rest.as_bytes();
    if rb.len() < 12 {
        return None;
    }
    let date_ok = rb[0..4].iter().all(|b| b.is_ascii_digit())
        && rb[4] == b'-'
        && rb[5..7].iter().all(|b| b.is_ascii_digit())
        && rb[7] == b'-'
        && rb[8..10].iter().all(|b| b.is_ascii_digit())
        && rb[10] == b'-';
    if !date_ok {
        return None;
    }
    let tail = &rest[11..];
    let mut parts = tail.split('-');
    let away = parts.next()?;
    let home = parts.next()?;
    if parts.next().is_some()
        || away.is_empty()
        || home.is_empty()
        || !away.bytes().all(|b| b.is_ascii_alphanumeric())
        || !home.bytes().all(|b| b.is_ascii_alphanumeric())
    {
        return None;
    }
    let league_v = Value::str_of(league);
    let a = desk(league, &norm(&league_v, &Value::str_of(away)));
    let h = desk(league, &norm(&league_v, &Value::str_of(home)));
    match (a, h) {
        (Value::Str(x), Value::Str(y)) => Some(format!("{x}{y}")),
        _ => None,
    }
}

/// Write one tape row, retrying transient failures (the VM's
/// disk quota answers EDQUOT in bursts) for up to ~60 s before
/// giving up. Added 2026-12-28 (OPS-235 lane): the bare
/// `.expect()` here panicked the production follower on every
/// quota burst, and each supervisor restart rewound the fold to
/// the last board-cache save, so the witness crash-looped
/// through the night of Dec 27-28 instead of catching up. A
/// successful write emits exactly the same bytes as before;
/// only the failure path changed.
fn write_tape(w: &mut BufWriter<File>, bytes: &[u8], what: &str) {
    let mut attempt = 0;
    loop {
        match w.write_all(bytes) {
            Ok(()) => return,
            Err(e) => {
                attempt += 1;
                if attempt > 30 {
                    panic!("{what}: {e}");
                }
                eprintln!(
                    "[witness] {what} failed ({e}); retry {attempt}/30 in 2s"
                );
                std::thread::sleep(std::time::Duration::from_secs(2));
            }
        }
    }
}

/// Flush a tape with the same retry discipline as write_tape.
fn flush_tape(w: &mut BufWriter<File>, what: &str) {
    let mut attempt = 0;
    loop {
        match w.flush() {
            Ok(()) => return,
            Err(e) => {
                attempt += 1;
                if attempt > 30 {
                    panic!("{what}: {e}");
                }
                eprintln!(
                    "[witness] {what} failed ({e}); retry {attempt}/30 in 2s"
                );
                std::thread::sleep(std::time::Duration::from_secs(2));
            }
        }
    }
}

/// FNV-1a 64-bit, used only for catch-up shard partitioning.
/// Deterministic across processes and runs; replicated in the
/// lane's Python tooling to check shard balance before launch.
pub fn fnv1a_64(bytes: &[u8]) -> u64 {
    let mut h: u64 = 0xcbf29ce484222325;
    for b in bytes {
        h ^= *b as u64;
        h = h.wrapping_mul(0x100000001b3);
    }
    h
}

/// The shard a line id belongs to, out of `n`. String ids hash
/// by their bytes; any non-string id lands on shard 0 (every
/// worker computes the same predicate, so the partition stays
/// disjoint and complete either way).
pub fn shard_of_key(k: &PyKey, n: u64) -> u64 {
    match k {
        PyKey::Str(s) => fnv1a_64(s.as_bytes()) % n,
        _ => 0,
    }
}

pub fn shard_of_value(v: &Value, n: u64) -> u64 {
    shard_of_key(&PyKey::from_value(v), n)
}

/// A copy of `msg` holding only shard `k`'s lines, prices,
/// removed prices and removed line ids. Header fields (type,
/// live, seq, books) are carried through untouched: they are
/// global bookkeeping every shard tracks identically and none
/// of them influences per-line emission.
fn filter_msg_shard(msg: &Msg, k: u64, n: u64) -> Msg {
    Msg {
        typ: msg.typ.clone(),
        live: msg.live.clone(),
        seq: msg.seq.clone(),
        removed: msg
            .removed
            .iter()
            .filter(|v| shard_of_value(v, n) == k)
            .cloned()
            .collect(),
        lines: msg
            .lines
            .iter()
            .filter(|l| shard_of_value(&l.id, n) == k)
            .cloned()
            .collect(),
        prices: msg
            .prices
            .iter()
            .filter(|p| shard_of_value(&p.line_ref, n) == k)
            .cloned()
            .collect(),
        removed_prices: msg
            .removed_prices
            .iter()
            .filter(|p| shard_of_value(&p.line_ref, n) == k)
            .cloned()
            .collect(),
        books: msg.books.clone(),
    }
}

pub struct Witness {
    pub state: BoardState,
    /// Catch-up sharding (OPS-232 parallel fold): when set to
    /// (k, n), this witness folds only shard k of n, partitioned
    /// by line id. A line's state evolution and emissions depend
    /// only on records referencing that line, so the shards'
    /// tapes partition the sequential tape by line. None in
    /// production use; the live follower never sets it.
    pub shard: Option<(u64, u64)>,
    by_bb: FxHashMap<String, Value>,
    /// Witness._parse_cache (cleared on mapping reload).
    parse_cache: RefCell<FxHashMap<String, Option<String>>>,
    /// Witness._tk_cache (cleared on mapping reload).
    tk_cache: RefCell<FxHashMap<(PyKey, PyKey), Value>>,
    out_all: RollingTape,
    out_nba: RollingTape,
    pub emitted: u64,
    pub emitted_nba: u64,
}

impl Witness {
    pub fn new(
        mapping_path: &str,
        out_all: &str,
        out_nba: &str,
    ) -> std::io::Result<Witness> {
        Self::with_open_options(mapping_path, out_all, out_nba, false, DEFAULT_ROLL_BYTES)
    }

    pub fn new_with_roll(
        mapping_path: &str,
        out_all: &str,
        out_nba: &str,
        roll_bytes: u64,
    ) -> std::io::Result<Witness> {
        Self::with_open_options(mapping_path, out_all, out_nba, false, roll_bytes)
    }

    /// Append-mode variant used by the follower: the reference
    /// witness opens its tapes in append mode, and a shadow
    /// follower restart resumes its own tape the same way.
    #[allow(dead_code)]
    pub fn new_append(
        mapping_path: &str,
        out_all: &str,
        out_nba: &str,
    ) -> std::io::Result<Witness> {
        Self::with_open_options(mapping_path, out_all, out_nba, true, DEFAULT_ROLL_BYTES)
    }

    pub fn new_append_with_roll(
        mapping_path: &str,
        out_all: &str,
        out_nba: &str,
        roll_bytes: u64,
    ) -> std::io::Result<Witness> {
        Self::with_open_options(mapping_path, out_all, out_nba, true, roll_bytes)
    }

    fn with_open_options(
        mapping_path: &str,
        out_all: &str,
        out_nba: &str,
        append: bool,
        roll_bytes: u64,
    ) -> std::io::Result<Witness> {
        let mut w = Witness {
            state: BoardState::default(),
            shard: None,
            by_bb: FxHashMap::default(),
            parse_cache: RefCell::new(FxHashMap::default()),
            tk_cache: RefCell::new(FxHashMap::default()),
            out_all: RollingTape::open(
                out_all,
                append,
                roll_bytes,
                "write shadow tape (all)",
            )?,
            out_nba: RollingTape::open(
                out_nba,
                append,
                roll_bytes,
                "write shadow tape (nba)",
            )?,
            emitted: 0,
            emitted_nba: 0,
        };
        w.reload_mapping(mapping_path);
        Ok(w)
    }

    pub fn roll_count(&self) -> u64 {
        self.out_all.rolls + self.out_nba.rolls
    }

    pub fn max_roll_pause_ms(&self) -> f64 {
        self.out_all.max_roll_pause_ms.max(self.out_nba.max_roll_pause_ms)
    }

    /// Load (or reload) bestbook_mapping.json's by_bb_event table
    /// and clear the memo caches, mirroring _reload_mapping. A
    /// failed read keeps the previous table, like the reference.
    pub fn reload_mapping(&mut self, mapping_path: &str) {
        if let Ok(raw) = std::fs::read(mapping_path) {
            if let Ok(sj) = serde_json::from_slice::<serde_json::Value>(&raw) {
                let m = crate::value::from_sj(sj);
                let mut by_bb = FxHashMap::default();
                if let Some(Value::Object(pairs)) = m.get_ref("by_bb_event") {
                    for (k, v) in pairs {
                        by_bb.insert(k.clone(), v.clone());
                    }
                }
                self.by_bb = by_bb;
                self.parse_cache.borrow_mut().clear();
                self.tk_cache.borrow_mut().clear();
            }
        }
    }

    /// Witness.entry: the mapping entry for an event id, or None
    /// for the reference's {} (all reads on it yield Null).
    fn entry(&self, bb_event: &Value) -> Option<&Value> {
        match bb_event {
            Value::Str(s) => self.by_bb.get(s.as_ref()),
            _ => None,
        }
    }

    /// Witness.stamp_game.
    fn stamp_game(&self, e: Option<&Value>, bb_event: &Value) -> Value {
        if let Some(e) = e {
            let g = e.get_or_null("desk_code");
            if g.py_truthy() {
                return g;
            }
            let g = e.get_or_null("our_code");
            if g.py_truthy() {
                return g;
            }
        }
        match bb_event {
            Value::Str(s) => {
                if let Some(c) = self.parse_cache.borrow().get(s.as_ref()) {
                    return match c {
                        Some(g) => Value::str_of(g),
                        None => Value::Null,
                    };
                }
                let g = parse_game_code(s);
                self.parse_cache
                    .borrow_mut()
                    .insert(s.to_string(), g.clone());
                match g {
                    Some(g) => Value::str_of(&g),
                    None => Value::Null,
                }
            }
            _ => Value::Null,
        }
    }

    /// Witness.resolve_tk: memo over (line id, side), exactly the
    /// reference's cache (including its lifetime: cleared only on
    /// mapping reload).
    fn resolve_tk(&self, line: &Line, side: &Value) -> Value {
        if line.id.is_null() {
            return self.resolve_tk_uncached(line, side);
        }
        let key = (PyKey::from_value(&line.id), PyKey::from_value(side));
        if let Some(v) = self.tk_cache.borrow().get(&key) {
            return v.clone();
        }
        let v = self.resolve_tk_uncached(line, side);
        self.tk_cache.borrow_mut().insert(key, v.clone());
        v
    }

    /// Witness._resolve_tk.
    fn resolve_tk_uncached(&self, line: &Line, side: &Value) -> Value {
        let e = match self.entry(&line.event) {
            Some(e) if e.py_truthy() => e,
            _ => return Value::Null,
        };
        if !e.get_or_null("kalshi_event").py_truthy() {
            return Value::Null;
        }
        let tbe = e.get_or_null("kalshi_tickers_by_event");
        let tbe_pairs: &Vec<(String, Value)> = match &tbe {
            Value::Object(pairs) => pairs,
            _ => return Value::Null,
        };
        if matches!(&line.typ, Value::Str(t) if t.as_ref() == "moneyline") {
            let team = if matches!(side, Value::Str(t) if t.as_ref() == "yes") {
                e.get_or_null("away")
            } else {
                e.get_or_null("home")
            };
            let team_id = if team.py_truthy() {
                team.get_or_null("id")
            } else {
                Value::Null
            };
            let league = e.get_or_null("league");
            let want = norm(&league, &team_id);
            let kev = e.get_or_null("kalshi_event");
            if let Value::Str(kev_s) = &kev {
                for (ev, tks) in tbe_pairs {
                    if ev.as_str() == kev_s.as_ref() {
                        if let Value::Array(items) = tks {
                            for tk in items {
                                if let Value::Str(tk_s) = tk {
                                    let suffix =
                                        tk_s.rsplit('-').next().unwrap_or(tk_s);
                                    let got = norm(
                                        &league,
                                        &Value::str_of(suffix),
                                    );
                                    if py_eq(&got, &want) {
                                        return tk.clone();
                                    }
                                }
                            }
                        }
                        break;
                    }
                }
            }
            return Value::Null;
        }
        if matches!(&line.typ, Value::Str(t) if t.as_ref() == "total") {
            let strikes = e.get_or_null("kalshi_strikes");
            for (ev, tks) in tbe_pairs {
                if !ev.contains("TOTAL") {
                    continue;
                }
                if let Value::Array(items) = tks {
                    for tk in items {
                        if let Value::Str(tk_s) = tk {
                            let sv = strikes.get_or_null(tk_s);
                            if !sv.is_null() {
                                let a = sv.py_float();
                                let b = line.strike.py_float();
                                match (a, b) {
                                    (Some(x), Some(y)) if x == y => {
                                        return tk.clone()
                                    }
                                    (Some(_), Some(_)) => {}
                                    // CPython float() raises here
                                    // (e.g. strike is null): the
                                    // record dies mid-process.
                                    _ => panic!(
                                        "float() TypeError case in total resolve_tk"
                                    ),
                                }
                            }
                        }
                    }
                }
            }
            return Value::Null;
        }
        Value::Null
    }

    /// Witness.emit_price.
    pub fn emit_price(
        &mut self,
        rec_t: &Value,
        rec_utc: &Value,
        line: &Rc<Line>,
        p: &Price,
        removed: bool,
    ) {
        let ev_id = &line.event;
        // Mapping-derived fields, computed under a shared borrow
        // of the mapping table.
        let (game, ev_val, tk) = {
            let e = self.entry(ev_id);
            let game = self.stamp_game(e, ev_id);
            let ev_val = e
                .map(|x| x.get_or_null("kalshi_event"))
                .unwrap_or(Value::Null);
            let tk = self.resolve_tk(line, &p.side);
            (game, ev_val, tk)
        };
        let (quote_ts, quote_ts_src) = if !p.book_ts.is_null() {
            (p.book_ts.clone(), Value::str_of("book_ts"))
        } else if !p.since.is_null() {
            (p.since.clone(), Value::str_of("since"))
        } else {
            (Value::Null, Value::Null)
        };
        // is_one_sided: sides quoted for this row's book on this
        // line, unioned with this row's side. When the passed line
        // IS the board's current line object, the price index
        // holds exactly the list's (book, side) keys and the scan
        // reads those; otherwise the original list scan runs.
        let mut sides: Vec<PyKey> = vec![PyKey::from_value(&p.side)];
        let book_key = PyKey::from_value(&p.book);
        // The reference guards this fast path on `lid_self is not
        // None`: a null-id line never takes the index path there.
        let is_current = !line.id.is_null() && {
            let k = PyKey::from_value(&line.id);
            match self.state.lines.get(&k) {
                Some(cur) => Rc::ptr_eq(cur, line),
                None => false,
            }
        };
        let mut scanned = false;
        if is_current {
            let found = with_index(line, |idx| {
                for (k, _) in idx.iter() {
                    if k.0 == book_key && k.1 != PyKey::Null {
                        if !sides.contains(&k.1) {
                            sides.push(k.1.clone());
                        }
                        if sides.len() == 2 {
                            break;
                        }
                    }
                }
            });
            scanned = found.is_some();
        }
        if !scanned {
            let prices: Vec<Rc<Price>> = line.prices.borrow().clone();
            for q in &prices {
                if py_eq(&q.book, &p.book) && !q.side.is_null() {
                    let qk = PyKey::from_value(&q.side);
                    if !sides.contains(&qk) {
                        sides.push(qk);
                    }
                    if sides.len() == 2 {
                        break;
                    }
                }
            }
        }
        let player_id = if line.player.py_truthy() {
            match &line.player {
                Value::Object(_) => line.player.get_or_null("id"),
                // CPython: (truthy non-dict).get raises
                // AttributeError; the record dies mid-process.
                _ => panic!("truthy non-dict player in emit_price (CPython AttributeError case)"),
            }
        } else {
            Value::Null
        };
        let is_placeholder_cap = if p.prob.is_null() {
            false
        } else {
            match p.prob.py_float() {
                Some(pr) => pr >= 0.999 || pr <= 0.001,
                // CPython compares prob >= 0.999 directly; a
                // non-numeric prob raises TypeError there.
                None => panic!("non-numeric prob in emit_price (CPython TypeError case)"),
            }
        };
        // Serialize the row directly, in the reference's exact
        // key order, with json.dumps default separators.
        let mut s = String::with_capacity(384);
        s.push('{');
        dump_kv(&mut s, true, "t", rec_t);
        dump_kv(&mut s, false, "ts", rec_utc);
        dump_kv(&mut s, false, "source", &Value::str_of("bestbook"));
        dump_kv(&mut s, false, "game", &game);
        dump_kv(&mut s, false, "ev", &ev_val);
        dump_kv(&mut s, false, "tk", &tk);
        dump_kv(&mut s, false, "bb_event", ev_id);
        dump_kv(&mut s, false, "bb_line", &line.id);
        dump_kv(&mut s, false, "book", &p.book);
        dump_kv(&mut s, false, "market", &line.typ);
        dump_kv(&mut s, false, "period", &line.period);
        dump_kv(&mut s, false, "team", &line.team);
        dump_kv(&mut s, false, "player", &player_id);
        dump_kv(&mut s, false, "line", &line.strike);
        dump_kv(&mut s, false, "side", &p.side);
        dump_kv(&mut s, false, "prob", &p.prob);
        dump_kv(&mut s, false, "american", &p.american);
        dump_kv(&mut s, false, "decimal", &p.decimal);
        dump_kv(&mut s, false, "size", &p.size);
        dump_kv(&mut s, false, "fee", &p.fee);
        dump_kv(&mut s, false, "book_ts", &p.book_ts);
        dump_kv(&mut s, false, "quote_ts", &quote_ts);
        dump_kv(&mut s, false, "quote_ts_src", &quote_ts_src);
        dump_kv(&mut s, false, "ingest_ts", rec_t);
        dump_kv(
            &mut s,
            false,
            "depth_unverified",
            &Value::Bool(p.size.is_null()),
        );
        dump_kv(
            &mut s,
            false,
            "is_placeholder_cap",
            &Value::Bool(is_placeholder_cap),
        );
        dump_kv(
            &mut s,
            false,
            "is_one_sided",
            &Value::Bool(sides.len() == 1),
        );
        if removed {
            dump_kv(&mut s, false, "removed", &Value::Bool(true));
        }
        s.push('}');
        s.push('\n');
        self.out_all.write_row(s.as_bytes());
        self.emitted += 1;
        if let Value::Str(ev) = ev_id {
            if ev.starts_with("nba:") {
                self.out_nba.write_row(s.as_bytes());
                self.emitted_nba += 1;
            }
        }
    }

    /// Witness.flush_all: resync removals for every held price.
    fn flush_all(&mut self, rec_t: &Value, rec_utc: &Value) {
        let lines: Vec<Rc<Line>> = self.state.lines.values().cloned().collect();
        for line in &lines {
            let prices: Vec<Rc<Price>> = line.prices.borrow().clone();
            for p in &prices {
                self.emit_price(rec_t, rec_utc, line, p, true);
            }
        }
    }

    /// Witness.process / _process.
    pub fn process(&mut self, rec: &Record) {
        let msg = &rec.msg;
        if msg.type_is("resync") {
            self.flush_all(&rec.recv_t, &rec.recv_utc);
            self.state.apply(msg);
            return;
        }
        if !(msg.type_is("snapshot") || msg.type_is("update")) {
            self.state.apply(msg);
            return;
        }
        if let Some((k, n)) = self.shard {
            let filtered = filter_msg_shard(msg, k, n);
            self.process_diff(rec, &filtered);
        } else {
            self.process_diff(rec, msg);
        }
    }

    fn process_diff(&mut self, rec: &Record, msg: &Msg) {
        let rec_t = &rec.recv_t;
        let rec_utc = &rec.recv_utc;
        // affected: line ids in first-touch order across lines ->
        // prices -> removed_prices -> removed.
        let mut seen: FxHashSet<PyKey> = FxHashSet::default();
        let mut affected: Vec<PyKey> = Vec::new();
        for line in &msg.lines {
            let k = PyKey::from_value(&line.id);
            if seen.insert(k.clone()) {
                affected.push(k);
            }
        }
        // Per line, the keys this record's prices apply, in
        // last-application order.
        let mut applied_all: FxIndexMap<PyKey, FxIndexMap<(PyKey, PyKey), ()>> =
            FxIndexMap::default();
        for p in &msg.prices {
            if !p.line_ref.py_truthy() {
                continue;
            }
            let k = PyKey::from_value(&p.line_ref);
            if seen.insert(k.clone()) {
                affected.push(k.clone());
            }
            let d = applied_all.entry(k).or_default();
            let pk = p.key();
            d.shift_remove(&pk);
            d.insert(pk, ());
        }
        let mut rp_all: FxIndexMap<PyKey, FxHashSet<(PyKey, PyKey)>> = FxIndexMap::default();
        for p in &msg.removed_prices {
            if !p.line_ref.py_truthy() {
                continue;
            }
            let k = PyKey::from_value(&p.line_ref);
            if seen.insert(k.clone()) {
                affected.push(k.clone());
            }
            rp_all.entry(k).or_default().insert(p.key());
        }
        for lid in &msg.removed {
            let k = PyKey::from_value(lid);
            if seen.insert(k.clone()) {
                affected.push(k);
            }
        }
        // Lines the record replaces wholesale or drops: their
        // whole price list is in play.
        let mut full: FxHashSet<PyKey> = FxHashSet::default();
        for line in &msg.lines {
            full.insert(PyKey::from_value(&line.id));
        }
        for lid in &msg.removed {
            full.insert(PyKey::from_value(lid));
        }
        // Candidate (non-full) key sets.
        let mut cand: FxHashMap<PyKey, FxHashSet<(PyKey, PyKey)>> = FxHashMap::default();
        let mut applied: FxIndexMap<PyKey, FxIndexMap<(PyKey, PyKey), ()>> =
            FxIndexMap::default();
        let mut rp_keys: FxHashMap<PyKey, FxHashSet<(PyKey, PyKey)>> = FxHashMap::default();
        for (lid, d) in &applied_all {
            if !full.contains(lid) {
                applied.insert(lid.clone(), d.clone());
                cand.insert(lid.clone(), d.keys().cloned().collect());
            }
        }
        for (lid, s) in &rp_all {
            if !full.contains(lid) {
                rp_keys.insert(lid.clone(), s.clone());
                cand.entry(lid.clone())
                    .or_default()
                    .extend(s.iter().cloned());
            }
        }
        // Old-side snapshot.
        let mut old: FxIndexMap<(PyKey, PyKey, PyKey), (Rc<Line>, Rc<Price>)> =
            FxIndexMap::default();
        for lid in &affected {
            let line = match self.state.lines.get(lid) {
                Some(l) if l.truthy() => l.clone(),
                _ => continue,
            };
            if full.contains(lid) {
                let via_index = with_index(&line, |idx| {
                    for (k, p) in idx.iter() {
                        old.insert(
                            (lid.clone(), k.0.clone(), k.1.clone()),
                            (line.clone(), p.clone()),
                        );
                    }
                });
                if via_index.is_none() {
                    for p in line.prices.borrow().iter() {
                        let pk = p.key();
                        old.insert((lid.clone(), pk.0, pk.1), (line.clone(), p.clone()));
                    }
                }
            } else if let Some(keys) = cand.get(lid) {
                if keys.is_empty() {
                    continue;
                }
                let via_index = with_index(&line, |idx| {
                    for (k, p) in idx.iter() {
                        if keys.contains(k) {
                            old.insert(
                                (lid.clone(), k.0.clone(), k.1.clone()),
                                (line.clone(), p.clone()),
                            );
                        }
                    }
                });
                if via_index.is_none() {
                    for p in line.prices.borrow().iter() {
                        let pk = p.key();
                        if keys.contains(&pk) {
                            old.insert(
                                (lid.clone(), pk.0, pk.1),
                                (line.clone(), p.clone()),
                            );
                        }
                    }
                }
            }
        }
        self.state.apply(msg);
        // New-side scan.
        let mut new_keys: FxHashSet<(PyKey, PyKey, PyKey)> = FxHashSet::default();
        for lid in &affected {
            let line = match self.state.lines.get(lid) {
                Some(l) => l.clone(),
                None => continue,
            };
            if full.contains(lid) {
                let via_index = with_index(&line, |idx| {
                    for (k, p) in idx.iter() {
                        let kk = (lid.clone(), k.0.clone(), k.1.clone());
                        new_keys.insert(kk.clone());
                        match old.get(&kk) {
                            None => self.emit_price(rec_t, rec_utc, &line, p, false),
                            Some((_, pp)) => {
                                if !price_identity_eq(pp, p) {
                                    self.emit_price(rec_t, rec_utc, &line, p, false);
                                }
                            }
                        }
                    }
                });
                if via_index.is_none() {
                    let prices: Vec<Rc<Price>> = line.prices.borrow().clone();
                    for p in &prices {
                        let pk = p.key();
                        let kk = (lid.clone(), pk.0, pk.1);
                        new_keys.insert(kk.clone());
                        match old.get(&kk) {
                            None => self.emit_price(rec_t, rec_utc, &line, p, false),
                            Some((_, pp)) => {
                                if !price_identity_eq(pp, p) {
                                    self.emit_price(rec_t, rec_utc, &line, p, false);
                                }
                            }
                        }
                    }
                }
                continue;
            }
            let keys = match cand.get(lid) {
                Some(k) if !k.is_empty() => k,
                _ => continue,
            };
            let via_index = with_index(&line, |idx| {
                for k in keys {
                    if idx.contains_key(k) {
                        new_keys.insert((lid.clone(), k.0.clone(), k.1.clone()));
                    }
                }
                if let Some(app) = applied.get(lid) {
                    let rpk = rp_keys.get(lid);
                    for k in app.keys() {
                        if rpk.map(|s| s.contains(k)).unwrap_or(false) {
                            continue;
                        }
                        let p = match idx.get(k) {
                            Some(p) => p,
                            None => continue,
                        };
                        let kk = (lid.clone(), k.0.clone(), k.1.clone());
                        match old.get(&kk) {
                            None => self.emit_price(rec_t, rec_utc, &line, p, false),
                            Some((_, pp)) => {
                                if !price_identity_eq(pp, p) {
                                    self.emit_price(rec_t, rec_utc, &line, p, false);
                                }
                            }
                        }
                    }
                }
            });
            if via_index.is_none() {
                let prices: Vec<Rc<Price>> = line.prices.borrow().clone();
                for p in &prices {
                    let pk = p.key();
                    if !keys.contains(&pk) {
                        continue;
                    }
                    let kk = (lid.clone(), pk.0, pk.1);
                    new_keys.insert(kk.clone());
                    match old.get(&kk) {
                        None => self.emit_price(rec_t, rec_utc, &line, p, false),
                        Some((_, pp)) => {
                            if !price_identity_eq(pp, p) {
                                self.emit_price(rec_t, rec_utc, &line, p, false);
                            }
                        }
                    }
                }
            }
        }
        // Removal rows for old keys no longer held.
        for (k, (line, p)) in old.iter() {
            if !new_keys.contains(k) {
                self.emit_price(rec_t, rec_utc, line, p, true);
            }
        }
    }

    pub fn flush_outputs(&mut self) {
        self.out_all.flush();
        self.out_nba.flush();
    }
}

/// One `"key": value` pair of the emitted row, with json.dumps
/// default separators (", " between pairs, ": " after the key).
fn dump_kv(s: &mut String, first: bool, key: &str, v: &Value) {
    if !first {
        s.push_str(", ");
    }
    escape_json_string(key, s);
    s.push_str(": ");
    py_dumps(v, s);
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn roll_boundary_concatenation_matches_unrolled_and_mode_0660() {
        let dir = std::env::temp_dir().join(format!(
            "bestbook_witness_roll_test_{}",
            std::process::id()
        ));
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(&dir).unwrap();

        let target = dir.join("bestbook_books.jsonl");
        let link = dir.join("link_bestbook_books.jsonl");
        // Test rolling through a symlink pointing at target.
        std::os::unix::fs::symlink(&target, &link).unwrap();

        let rows: Vec<&[u8]> = vec![
            b"{\"row\": 1, \"pad\": \"aaaaaaaaaa\"}\n",
            b"{\"row\": 2, \"pad\": \"bbbbbbbbbb\"}\n",
            b"{\"row\": 3, \"pad\": \"cccccccccc\"}\n",
            b"{\"row\": 4, \"pad\": \"dddddddddd\"}\n",
            b"{\"row\": 5, \"pad\": \"eeeeeeeeee\"}\n",
        ];
        // Each row is 35 bytes; limit of 70 allows 2 rows per segment before rolling.
        let mut tape = RollingTape::open(&link, true, 70, "test tape").unwrap();
        let mut expected = Vec::new();
        for r in &rows {
            tape.write_row(r);
            expected.extend_from_slice(r);
        }
        tape.flush();
        drop(tape);

        // Symlink must still be a symlink to target.
        assert!(std::fs::symlink_metadata(&link)
            .unwrap()
            .file_type()
            .is_symlink());
        // Fresh target should have mode 0660.
        let mode = std::fs::metadata(&target).unwrap().permissions().mode() & 0o777;
        assert_eq!(mode, 0o660, "expected mode 0660, got {mode:o}");

        // Gather rotated files sorted by name (UTC stamp ascending), then target.
        let mut rotated: Vec<PathBuf> = std::fs::read_dir(&dir)
            .unwrap()
            .flatten()
            .map(|e| e.path())
            .filter(|p| {
                let name = p.file_name().unwrap().to_string_lossy();
                name.starts_with("bestbook_books.jsonl.") && name.ends_with(".jsonl")
            })
            .collect();
        rotated.sort();
        assert_eq!(rotated.len(), 2, "expected 2 rotated segments, got {rotated:?}");

        let mut combined = Vec::new();
        for p in &rotated {
            let b = std::fs::read(p).unwrap();
            assert!(b.len() <= 70, "rotated segment exceeded limit: {}", b.len());
            combined.extend_from_slice(&b);
        }
        let tail = std::fs::read(&target).unwrap();
        assert!(tail.len() <= 70);
        combined.extend_from_slice(&tail);
        assert_eq!(combined, expected);

        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn roll_limit_reserve_margin() {
        assert_eq!(
            effective_roll_limit(DEFAULT_ROLL_BYTES),
            DEFAULT_ROLL_BYTES - ROLL_RESERVE_BYTES
        );
        assert_eq!(effective_roll_limit(10 * 1024 * 1024), 6 * 1024 * 1024);
        assert_eq!(effective_roll_limit(4096), 4096);
    }
}
