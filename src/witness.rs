//! Port of bestbook_witness.Witness: mapping-backed stamping
//! (game / ev / tk), the snapshot/update candidate diff, resync
//! flushes, and emit_price with its exact row layout.

use std::cell::RefCell;
use std::fs::{File, Permissions};
use std::io::{BufWriter, Write};
use std::os::unix::fs::{OpenOptionsExt, PermissionsExt};
use std::path::{Path, PathBuf};
use std::rc::Rc;
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

use crate::board_cache::roll_stamp_utc;
use crate::log::{
    self, StatusFile, StatusRecord, DEFAULT_ALERT_PATH, EXIT_DISK_EXHAUSTED,
    RETENTION_CAP_BYTES, STATUS_DEGRADED_DISK_FULL, STATUS_OK,
};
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

/// Minimal internal abstraction over a rolling tape output so unit tests
/// can inject write/flush/probe failures without touching the filesystem.
pub trait TapeSink {
    fn write_all(&mut self, bytes: &[u8]) -> std::io::Result<()>;
    fn flush(&mut self) -> std::io::Result<()>;
    fn roll(&mut self) -> std::io::Result<()>;
    fn probe(&mut self) -> std::io::Result<()>;
    fn current_bytes(&self) -> u64;
    fn effective_limit(&self) -> u64;
    fn rolls(&self) -> u64;
    fn max_roll_pause_ms(&self) -> f64;
    fn add_bytes(&mut self, n: u64);
    fn target_dir(&self) -> Option<&Path>;
    fn protected_paths(&self) -> Vec<PathBuf>;
    fn label(&self) -> &'static str;
}

pub struct RollingTape {
    orig_path: PathBuf,
    target_path: PathBuf,
    target_parent: PathBuf,
    writer: Option<BufWriter<File>>,
    pub current_bytes: u64,
    #[allow(dead_code)]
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
        let target_parent = target_path
            .parent()
            .filter(|p| !p.as_os_str().is_empty())
            .unwrap_or_else(|| Path::new("."))
            .to_path_buf();
        Ok(Self {
            orig_path,
            target_path,
            target_parent,
            writer: Some(BufWriter::with_capacity(1024 * 1024, file)),
            current_bytes,
            roll_limit,
            effective_limit: effective_roll_limit(roll_limit),
            rolls: 0,
            max_roll_pause_ms: 0.0,
            label,
        })
    }

    /// Roll the current segment: flush (best-effort during recovery), close,
    /// rename target to `<target>.<UTC %Y%m%dT%H%M%SZ>.jsonl`, recreate target
    /// with mode 0660, reopen through `orig_path` for subsequent writes.
    pub fn roll(&mut self) -> std::io::Result<()> {
        let t0 = Instant::now();
        if let Some(mut w) = self.writer.take() {
            let _ = w.flush();
            drop(w);
        }
        let rolled = next_rotated_path(&self.target_path, SystemTime::now());
        std::fs::rename(&self.target_path, &rolled)?;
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

    #[cfg(test)]
    pub fn write_row(&mut self, bytes: &[u8]) {
        if self.effective_limit > 0
            && self.current_bytes > 0
            && self.current_bytes.saturating_add(bytes.len() as u64) > self.effective_limit
        {
            self.roll().expect("test roll");
        }
        TapeSink::write_all(self, bytes).expect("test write");
        self.add_bytes(bytes.len() as u64);
    }

    #[cfg(test)]
    pub fn flush(&mut self) {
        let _ = TapeSink::flush(self);
    }
}

impl TapeSink for RollingTape {
    fn write_all(&mut self, bytes: &[u8]) -> std::io::Result<()> {
        match self.writer.as_mut() {
            Some(w) => w.write_all(bytes),
            None => Err(std::io::Error::new(
                std::io::ErrorKind::BrokenPipe,
                "tape writer closed",
            )),
        }
    }

    fn flush(&mut self) -> std::io::Result<()> {
        match self.writer.as_mut() {
            Some(w) => w.flush(),
            None => Ok(()),
        }
    }

    fn roll(&mut self) -> std::io::Result<()> {
        RollingTape::roll(self)
    }

    fn probe(&mut self) -> std::io::Result<()> {
        let probe_path = self
            .target_parent
            .join(format!(".witness_probe.{}.tmp", std::process::id()));
        let res = (|| -> std::io::Result<()> {
            let mut f = std::fs::OpenOptions::new()
                .create(true)
                .truncate(true)
                .write(true)
                .open(&probe_path)?;
            f.write_all(b"probe\n")?;
            f.sync_all()?;
            Ok(())
        })();
        let _ = std::fs::remove_file(&probe_path);
        res
    }

    fn current_bytes(&self) -> u64 {
        self.current_bytes
    }

    fn effective_limit(&self) -> u64 {
        self.effective_limit
    }

    fn rolls(&self) -> u64 {
        self.rolls
    }

    fn max_roll_pause_ms(&self) -> f64 {
        self.max_roll_pause_ms
    }

    fn add_bytes(&mut self, n: u64) {
        self.current_bytes = self.current_bytes.saturating_add(n);
    }

    fn target_dir(&self) -> Option<&Path> {
        Some(&self.target_parent)
    }

    fn protected_paths(&self) -> Vec<PathBuf> {
        vec![self.orig_path.clone(), self.target_path.clone()]
    }

    fn label(&self) -> &'static str {
        self.label
    }
}

fn now_epoch_s() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap_or_default()
        .as_secs()
}

fn format_recovery_gap(gap_start: &str, gap_end: &str, dropped_records: u64) -> String {
    let mut s = String::with_capacity(160);
    s.push_str("{\"type\": \"RECOVERY_GAP\", \"gap_start_utc\": ");
    escape_json_string(gap_start, &mut s);
    s.push_str(", \"gap_end_utc\": ");
    escape_json_string(gap_end, &mut s);
    s.push_str(&format!(", \"dropped_records\": {dropped_records}}}\n"));
    s
}

/// EDQUOT/ENOSPC resilience state machine (OPS-232 Build 1, Item 4).
pub struct DiskGuard {
    pub degraded: bool,
    pub degraded_since_epoch: u64,
    pub last_probe_epoch: u64,
    pub last_alert_epoch: u64,
    pub dropped_records: u64,
    pub dropped_bytes: u64,
    pub episode_count: u64,
    pub gap_start_utc: String,
    pub gap_end_utc: String,
    pub exhausted: bool,
    status_file: Option<StatusFile>,
    shadow_dir: Option<PathBuf>,
    alert_path: PathBuf,
    retry_delays: [Duration; 3],
    probe_interval_s: u64,
    alert_interval_s: u64,
    degraded_exit_s: u64,
    cap_bytes: u64,
    tmp_min_age_s: u64,
    exit_on_exhausted: bool,
}

impl Default for DiskGuard {
    fn default() -> Self {
        Self {
            degraded: false,
            degraded_since_epoch: 0,
            last_probe_epoch: 0,
            last_alert_epoch: 0,
            dropped_records: 0,
            dropped_bytes: 0,
            episode_count: 0,
            gap_start_utc: String::new(),
            gap_end_utc: String::new(),
            exhausted: false,
            status_file: None,
            shadow_dir: None,
            alert_path: PathBuf::from(DEFAULT_ALERT_PATH),
            retry_delays: [
                Duration::from_millis(100),
                Duration::from_millis(500),
                Duration::from_millis(2000),
            ],
            probe_interval_s: 5,
            alert_interval_s: 300,
            degraded_exit_s: 900,
            cap_bytes: RETENTION_CAP_BYTES,
            tmp_min_age_s: 60,
            exit_on_exhausted: true,
        }
    }
}

impl DiskGuard {
    pub fn configure(&mut self, shadow_dir: &Path) {
        self.shadow_dir = Some(shadow_dir.to_path_buf());
        let status_path = shadow_dir.join("witness_status.bin");
        match StatusFile::open_prealloc(&status_path) {
            Ok(sf) => {
                self.status_file = Some(sf);
                self.write_status();
            }
            Err(e) => {
                log::log_err(&format!(
                    "[witness] status file prealloc failed ({}): {e}",
                    status_path.display()
                ));
            }
        }
    }

    pub fn write_status(&self) {
        if let Some(sf) = &self.status_file {
            sf.write(&StatusRecord {
                state: if self.degraded {
                    STATUS_DEGRADED_DISK_FULL
                } else {
                    STATUS_OK
                },
                degraded_since_epoch: self.degraded_since_epoch,
                dropped_records: self.dropped_records,
                dropped_bytes: self.dropped_bytes,
                last_probe_epoch: self.last_probe_epoch,
                episode_count: self.episode_count,
            });
        }
    }

    fn run_reclaim(&self, all: &dyn TapeSink, nba: &dyn TapeSink) {
        let Some(shadow_dir) = &self.shadow_dir else {
            return;
        };
        let mut tape_dirs = Vec::new();
        if let Some(d) = all.target_dir() {
            tape_dirs.push(d.to_path_buf());
        }
        if let Some(d) = nba.target_dir() {
            if !tape_dirs.iter().any(|x| x == d) {
                tape_dirs.push(d.to_path_buf());
            }
        }
        let mut protected = all.protected_paths();
        protected.extend(nba.protected_paths());
        let rep = log::janitor_reclaim(
            &tape_dirs,
            shadow_dir,
            &protected,
            self.cap_bytes,
            self.tmp_min_age_s,
        );
        log::log_err(&format!(
            "[witness] janitor reclaim done: deleted={} freed_bytes={}",
            rep.deleted_files, rep.freed_bytes
        ));
    }

    fn enter_degraded(&mut self, rec_utc: &str, row_len: u64, now_epoch: u64, reason: &str) {
        self.degraded = true;
        self.episode_count += 1;
        self.degraded_since_epoch = now_epoch;
        self.last_probe_epoch = now_epoch;
        self.last_alert_epoch = now_epoch;
        if row_len > 0 {
            self.dropped_records += 1;
            self.dropped_bytes = self.dropped_bytes.saturating_add(row_len);
        }
        self.gap_start_utc = rec_utc.to_string();
        self.gap_end_utc = rec_utc.to_string();
        self.write_status();
        let msg = format!(
            "[witness] DEGRADED_DISK_FULL episode={} epoch={} reason={}",
            self.episode_count, now_epoch, reason
        );
        log::fire_disk_alert(&self.alert_path, &msg);
    }

    fn maybe_recover_or_exhaust(
        &mut self,
        all: &mut dyn TapeSink,
        nba: &mut dyn TapeSink,
        now_epoch: u64,
    ) -> bool {
        if now_epoch.saturating_sub(self.last_probe_epoch) < self.probe_interval_s {
            return false;
        }
        self.last_probe_epoch = now_epoch;
        if all.probe().is_ok() && nba.probe().is_ok() {
            let roll_all = all.roll();
            let roll_nba = nba.roll();
            if roll_all.is_ok() && roll_nba.is_ok() {
                let gap = format_recovery_gap(
                    &self.gap_start_utc,
                    &self.gap_end_utc,
                    self.dropped_records,
                );
                let gb = gap.as_bytes();
                let w1 = all.write_all(gb).and_then(|_| all.flush());
                let w2 = nba.write_all(gb).and_then(|_| nba.flush());
                if w1.is_ok() && w2.is_ok() {
                    all.add_bytes(gb.len() as u64);
                    nba.add_bytes(gb.len() as u64);
                    log::log_err(&format!(
                        "[witness] RECOVERY_GAP emitted; resuming (dropped_records={} dropped_bytes={})",
                        self.dropped_records, self.dropped_bytes
                    ));
                    self.degraded = false;
                    self.degraded_since_epoch = 0;
                    self.write_status();
                    return true;
                }
            }
        }
        // Still unable to write.
        if now_epoch.saturating_sub(self.degraded_since_epoch) >= self.degraded_exit_s {
            self.write_status();
            let msg = format!(
                "[witness] DEGRADED_DISK_FULL_EXIT code={} degraded_s={} dropped_records={} dropped_bytes={}",
                EXIT_DISK_EXHAUSTED,
                now_epoch.saturating_sub(self.degraded_since_epoch),
                self.dropped_records,
                self.dropped_bytes
            );
            log::fire_disk_alert(&self.alert_path, &msg);
            self.exhausted = true;
            if self.exit_on_exhausted {
                std::process::exit(EXIT_DISK_EXHAUSTED);
            }
            return false;
        }
        if now_epoch.saturating_sub(self.last_alert_epoch) >= self.alert_interval_s {
            self.last_alert_epoch = now_epoch;
            let msg = format!(
                "[witness] DEGRADED_DISK_FULL_ALERT degraded_s={} dropped_records={} dropped_bytes={}",
                now_epoch.saturating_sub(self.degraded_since_epoch),
                self.dropped_records,
                self.dropped_bytes
            );
            log::fire_disk_alert(&self.alert_path, &msg);
        }
        self.write_status();
        false
    }

    fn write_one_with_roll(sink: &mut dyn TapeSink, bytes: &[u8]) -> std::io::Result<()> {
        let lim = sink.effective_limit();
        if lim > 0
            && sink.current_bytes() > 0
            && sink.current_bytes().saturating_add(bytes.len() as u64) > lim
        {
            sink.roll()?;
        }
        sink.write_all(bytes)?;
        sink.add_bytes(bytes.len() as u64);
        Ok(())
    }

    /// Emit a row to `all` (and `nba` if `is_nba`). Returns `(wrote_all, wrote_nba)`.
    pub fn emit_row_pair(
        &mut self,
        all: &mut dyn TapeSink,
        nba: &mut dyn TapeSink,
        bytes: &[u8],
        is_nba: bool,
        rec_utc: &str,
        now_epoch: u64,
    ) -> (bool, bool) {
        if self.degraded {
            let recovered = self.maybe_recover_or_exhaust(all, nba, now_epoch);
            if !recovered {
                if !rec_utc.is_empty() {
                    self.gap_end_utc = rec_utc.to_string();
                }
                self.dropped_records += 1;
                self.dropped_bytes = self.dropped_bytes.saturating_add(bytes.len() as u64);
                return (false, false);
            }
        }

        // Write `all`.
        if let Err(e) = Self::write_one_with_roll(all, bytes) {
            log::log_err(&format!(
                "[witness] {} failed ({e}); running reclaim + 3 retries",
                all.label()
            ));
            self.run_reclaim(all, nba);
            let mut ok = false;
            let mut last_err = e;
            for (i, delay) in self.retry_delays.iter().enumerate() {
                if !delay.is_zero() {
                    std::thread::sleep(*delay);
                }
                match Self::write_one_with_roll(all, bytes) {
                    Ok(()) => {
                        ok = true;
                        break;
                    }
                    Err(e2) => {
                        log::log_err(&format!(
                            "[witness] {} retry {}/3 failed ({e2})",
                            all.label(),
                            i + 1
                        ));
                        last_err = e2;
                    }
                }
            }
            if !ok {
                self.enter_degraded(rec_utc, bytes.len() as u64, now_epoch, &last_err.to_string());
                return (false, false);
            }
        }

        if !is_nba {
            return (true, false);
        }

        // Write `nba`.
        if let Err(e) = Self::write_one_with_roll(nba, bytes) {
            log::log_err(&format!(
                "[witness] {} failed ({e}); running reclaim + 3 retries",
                nba.label()
            ));
            self.run_reclaim(all, nba);
            let mut ok = false;
            let mut last_err = e;
            for (i, delay) in self.retry_delays.iter().enumerate() {
                if !delay.is_zero() {
                    std::thread::sleep(*delay);
                }
                match Self::write_one_with_roll(nba, bytes) {
                    Ok(()) => {
                        ok = true;
                        break;
                    }
                    Err(e2) => {
                        log::log_err(&format!(
                            "[witness] {} retry {}/3 failed ({e2})",
                            nba.label(),
                            i + 1
                        ));
                        last_err = e2;
                    }
                }
            }
            if !ok {
                self.enter_degraded(rec_utc, bytes.len() as u64, now_epoch, &last_err.to_string());
                return (true, false);
            }
        }
        (true, true)
    }

    pub fn flush_both(&mut self, all: &mut dyn TapeSink, nba: &mut dyn TapeSink, now_epoch: u64) {
        if self.degraded {
            return;
        }
        let res = all.flush().and_then(|_| nba.flush());
        if let Err(e) = res {
            log::log_err(&format!(
                "[witness] flush failed ({e}); running reclaim + 3 retries"
            ));
            self.run_reclaim(all, nba);
            let mut last_err = e;
            for (i, delay) in self.retry_delays.iter().enumerate() {
                if !delay.is_zero() {
                    std::thread::sleep(*delay);
                }
                match all.flush().and_then(|_| nba.flush()) {
                    Ok(()) => return,
                    Err(e2) => {
                        log::log_err(&format!("[witness] flush retry {}/3 failed ({e2})", i + 1));
                        last_err = e2;
                    }
                }
            }
            self.enter_degraded("", 0, now_epoch, &last_err.to_string());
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

// Old write_tape / flush_tape retry-then-panic helpers replaced by DiskGuard (Build 1, Item 4).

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
    out_all: Box<dyn TapeSink>,
    out_nba: Box<dyn TapeSink>,
    pub disk: DiskGuard,
    pub emitted: u64,
    pub emitted_nba: u64,
}

impl Witness {
    #[allow(dead_code)]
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
            out_all: Box::new(RollingTape::open(
                out_all,
                append,
                roll_bytes,
                "write shadow tape (all)",
            )?),
            out_nba: Box::new(RollingTape::open(
                out_nba,
                append,
                roll_bytes,
                "write shadow tape (nba)",
            )?),
            disk: DiskGuard::default(),
            emitted: 0,
            emitted_nba: 0,
        };
        w.reload_mapping(mapping_path);
        Ok(w)
    }

    pub fn configure_disk_guard(&mut self, shadow_dir: &Path) {
        self.disk.configure(shadow_dir);
    }

    pub fn reclaim_now(&self) {
        self.disk
            .run_reclaim(self.out_all.as_ref(), self.out_nba.as_ref());
    }

    pub fn roll_count(&self) -> u64 {
        self.out_all.rolls() + self.out_nba.rolls()
    }

    pub fn max_roll_pause_ms(&self) -> f64 {
        self.out_all.max_roll_pause_ms().max(self.out_nba.max_roll_pause_ms())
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
        let is_nba = matches!(ev_id, Value::Str(ev) if ev.starts_with("nba:"));
        let utc_s = match rec_utc {
            Value::Str(u) => u.as_ref(),
            _ => "",
        };
        let (wrote_all, wrote_nba) = self.disk.emit_row_pair(
            self.out_all.as_mut(),
            self.out_nba.as_mut(),
            s.as_bytes(),
            is_nba,
            utc_s,
            now_epoch_s(),
        );
        if wrote_all {
            self.emitted += 1;
        }
        if wrote_nba {
            self.emitted_nba += 1;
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
        self.disk
            .flush_both(self.out_all.as_mut(), self.out_nba.as_mut(), now_epoch_s());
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

    struct FaultyTapeSink {
        fail_writes: bool,
        fail_probe: bool,
        segments: Vec<Vec<u8>>,
        cur: Vec<u8>,
        rolls: u64,
        label: &'static str,
    }

    impl FaultyTapeSink {
        fn new(label: &'static str) -> Self {
            Self {
                fail_writes: false,
                fail_probe: false,
                segments: Vec::new(),
                cur: Vec::new(),
                rolls: 0,
                label,
            }
        }
    }

    impl TapeSink for FaultyTapeSink {
        fn write_all(&mut self, bytes: &[u8]) -> std::io::Result<()> {
            if self.fail_writes {
                return Err(std::io::Error::from_raw_os_error(122)); // EDQUOT
            }
            self.cur.extend_from_slice(bytes);
            Ok(())
        }
        fn flush(&mut self) -> std::io::Result<()> {
            if self.fail_writes {
                return Err(std::io::Error::from_raw_os_error(122));
            }
            Ok(())
        }
        fn roll(&mut self) -> std::io::Result<()> {
            let old = std::mem::take(&mut self.cur);
            self.segments.push(old);
            self.rolls += 1;
            Ok(())
        }
        fn probe(&mut self) -> std::io::Result<()> {
            if self.fail_probe {
                return Err(std::io::Error::from_raw_os_error(122));
            }
            Ok(())
        }
        fn current_bytes(&self) -> u64 {
            self.cur.len() as u64
        }
        fn effective_limit(&self) -> u64 {
            u64::MAX
        }
        fn rolls(&self) -> u64 {
            self.rolls
        }
        fn max_roll_pause_ms(&self) -> f64 {
            0.0
        }
        fn add_bytes(&mut self, _n: u64) {}
        fn target_dir(&self) -> Option<&Path> {
            None
        }
        fn protected_paths(&self) -> Vec<PathBuf> {
            Vec::new()
        }
        fn label(&self) -> &'static str {
            self.label
        }
    }

    #[test]
    fn degraded_state_machine_emits_recovery_gap_on_clear() {
        let dir = std::env::temp_dir().join(format!(
            "bestbook_degraded_recover_{}",
            std::process::id()
        ));
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(&dir).unwrap();
        let alert = dir.join("disk_full.alert");

        let mut guard = DiskGuard::default();
        guard.configure(&dir);
        guard.alert_path = alert.clone();
        guard.retry_delays = [Duration::ZERO, Duration::ZERO, Duration::ZERO];
        guard.exit_on_exhausted = false;

        let mut all = FaultyTapeSink::new("all");
        let mut nba = FaultyTapeSink::new("nba");

        // Healthy write.
        let (wa, wn) = guard.emit_row_pair(&mut all, &mut nba, b"row0\n", true, "t0", 1000);
        assert_eq!((wa, wn), (true, true));
        assert!(!guard.degraded);

        // Inject persistent EDQUOT on writes and probes.
        all.fail_writes = true;
        all.fail_probe = true;
        let (wa, wn) = guard.emit_row_pair(&mut all, &mut nba, b"row1\n", true, "2026-12-30T00:00:01Z", 1001);
        assert_eq!((wa, wn), (false, false));
        assert!(guard.degraded);
        assert_eq!(guard.episode_count, 1);
        assert_eq!(guard.dropped_records, 1);
        assert!(alert.exists(), "alert file must be written immediately");

        // Second dropped record updates gap_end_utc.
        let (wa, wn) = guard.emit_row_pair(&mut all, &mut nba, b"row2\n", true, "2026-12-30T00:00:04Z", 1004);
        assert_eq!((wa, wn), (false, false));
        assert_eq!(guard.dropped_records, 2);
        assert_eq!(guard.gap_end_utc, "2026-12-30T00:00:04Z");

        // Clear fault and advance clock past probe interval (5 s).
        all.fail_writes = false;
        all.fail_probe = false;
        let (wa, wn) = guard.emit_row_pair(&mut all, &mut nba, b"row3\n", true, "2026-12-30T00:00:10Z", 1010);
        assert_eq!((wa, wn), (true, true));
        assert!(!guard.degraded);
        assert_eq!(all.rolls, 1);
        assert_eq!(nba.rolls, 1);

        let expected_gap = "{\"type\": \"RECOVERY_GAP\", \"gap_start_utc\": \"2026-12-30T00:00:01Z\", \"gap_end_utc\": \"2026-12-30T00:00:04Z\", \"dropped_records\": 2}\n";
        let all_str = String::from_utf8(all.cur.clone()).unwrap();
        let nba_str = String::from_utf8(nba.cur.clone()).unwrap();
        assert!(all_str.starts_with(expected_gap), "all_str={all_str}");
        assert!(nba_str.starts_with(expected_gap), "nba_str={nba_str}");
        assert!(all_str.ends_with("row3\n"));
        assert!(nba_str.ends_with("row3\n"));

        // Status file must be cleared to OK with cumulative counters intact.
        let sf = guard.status_file.as_ref().unwrap();
        let st = sf.read().unwrap();
        assert_eq!(st.state, STATUS_OK);
        assert_eq!(st.dropped_records, 2);
        assert_eq!(st.episode_count, 1);

        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn degraded_state_machine_sets_exhausted_after_timeout() {
        let dir = std::env::temp_dir().join(format!(
            "bestbook_degraded_timeout_{}",
            std::process::id()
        ));
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(&dir).unwrap();

        let mut guard = DiskGuard::default();
        guard.configure(&dir);
        guard.alert_path = dir.join("disk_full.alert");
        guard.retry_delays = [Duration::ZERO, Duration::ZERO, Duration::ZERO];
        guard.degraded_exit_s = 900; // 15 min
        guard.exit_on_exhausted = false;

        let mut all = FaultyTapeSink::new("all");
        let mut nba = FaultyTapeSink::new("nba");
        all.fail_writes = true;
        all.fail_probe = true;

        guard.emit_row_pair(&mut all, &mut nba, b"r1\n", false, "t1", 1000);
        assert!(guard.degraded);
        assert!(!guard.exhausted);

        // At 14m54s: not exhausted yet.
        guard.emit_row_pair(&mut all, &mut nba, b"r2\n", false, "t2", 1000 + 894);
        assert!(guard.degraded);
        assert!(!guard.exhausted);

        // At 15m00s (and >5s after last probe): exhausted flag set (production calls exit(78)).
        guard.emit_row_pair(&mut all, &mut nba, b"r3\n", false, "t3", 1000 + 900);
        assert!(guard.exhausted);
        let st = guard.status_file.as_ref().unwrap().read().unwrap();
        assert_eq!(st.state, STATUS_DEGRADED_DISK_FULL);

        let _ = std::fs::remove_dir_all(&dir);
    }
}
