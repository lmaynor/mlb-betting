//! Non-panicking log sink and pre-allocated status file / janitor reclaim
//! (OPS-232 Build 1, Item 4).
//!
//! Nothing in `log_err` / `log_out` / `write_stdout_ignore` may panic on
//! EDQUOT, ENOSPC, or EPIPE: write errors are silently ignored and counted
//! in `DROPPED_LOG_LINES`.

use std::fs::{File, OpenOptions};
use std::io::Write;
use std::os::unix::fs::FileExt;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::Mutex;
use std::time::{SystemTime, UNIX_EPOCH};

static STDERR_LOCK: Mutex<()> = Mutex::new(());
static STDOUT_LOCK: Mutex<()> = Mutex::new(());
static DROPPED_LOG_LINES: AtomicU64 = AtomicU64::new(0);

/// Exit code when disk stays exhausted continuously for 15 minutes.
pub const EXIT_DISK_EXHAUSTED: i32 = 78;
/// Retention ceiling mirrored from `tape_retention_cap.py` (275 GiB).
pub const RETENTION_CAP_BYTES: u64 = 275 * 1024 * 1024 * 1024;
/// Fixed pre-allocated size of `witness_status.bin`.
pub const STATUS_FILE_LEN: usize = 256;
pub const STATUS_OK: u8 = 0;
pub const STATUS_DEGRADED_DISK_FULL: u8 = 1;
/// Out-of-band alert file path on /tmp (separate filesystem from tape store).
pub const DEFAULT_ALERT_PATH: &str = "/tmp/bestbook_witness_disk_full.alert";
/// Bounded deletions per janitor reclaim pass.
const MAX_RECLAIM_DELETIONS: usize = 256;

/// Write one line to stderr under a Mutex, ignoring all errors and counting
/// dropped lines. Never panics.
pub fn log_err(msg: &str) {
    let _guard = STDERR_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let mut err = std::io::stderr();
    if err.write_all(msg.as_bytes()).is_err() || err.write_all(b"\n").is_err() {
        DROPPED_LOG_LINES.fetch_add(1, Ordering::Relaxed);
        return;
    }
    if err.flush().is_err() {
        DROPPED_LOG_LINES.fetch_add(1, Ordering::Relaxed);
    }
}

/// Write one line to stdout under a Mutex, ignoring all errors and counting
/// dropped lines. Never panics.
pub fn log_out(msg: &str) {
    let _guard = STDOUT_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let mut out = std::io::stdout();
    if out.write_all(msg.as_bytes()).is_err() || out.write_all(b"\n").is_err() {
        DROPPED_LOG_LINES.fetch_add(1, Ordering::Relaxed);
        return;
    }
    if out.flush().is_err() {
        DROPPED_LOG_LINES.fetch_add(1, Ordering::Relaxed);
    }
}

/// Write final machine-readable summary line to stdout, ignoring errors.
pub fn write_stdout_ignore(line: &str) {
    log_out(line);
}

/// Total log lines dropped due to stderr/stdout write errors.
pub fn dropped_lines() -> u64 {
    DROPPED_LOG_LINES.load(Ordering::Relaxed)
}

/// Fixed-layout status record stored in the pre-allocated 256-byte
/// `<shadow_dir>/witness_status.bin`.
///
/// Layout (little-endian, trailing bytes zero-padded to 256):
///   [0]      state (0 = OK, 1 = DEGRADED_DISK_FULL)
///   [1..9]   degraded_since_epoch (u64)
///   [9..17]  dropped_records (u64)
///   [17..25] dropped_bytes (u64)
///   [25..33] last_probe_epoch (u64)
///   [33..41] episode_count (u64)
///   [41..256] zeros
#[derive(Clone, Debug, Default, PartialEq, Eq)]
pub struct StatusRecord {
    pub state: u8,
    pub degraded_since_epoch: u64,
    pub dropped_records: u64,
    pub dropped_bytes: u64,
    pub last_probe_epoch: u64,
    pub episode_count: u64,
}

impl StatusRecord {
    pub fn encode(&self) -> [u8; STATUS_FILE_LEN] {
        let mut buf = [0u8; STATUS_FILE_LEN];
        buf[0] = self.state;
        buf[1..9].copy_from_slice(&self.degraded_since_epoch.to_le_bytes());
        buf[9..17].copy_from_slice(&self.dropped_records.to_le_bytes());
        buf[17..25].copy_from_slice(&self.dropped_bytes.to_le_bytes());
        buf[25..33].copy_from_slice(&self.last_probe_epoch.to_le_bytes());
        buf[33..41].copy_from_slice(&self.episode_count.to_le_bytes());
        buf
    }

    pub fn decode(buf: &[u8]) -> Option<Self> {
        if buf.len() < STATUS_FILE_LEN {
            return None;
        }
        let rd_u64 = |off: usize| -> u64 {
            let mut b = [0u8; 8];
            b.copy_from_slice(&buf[off..off + 8]);
            u64::from_le_bytes(b)
        };
        Some(Self {
            state: buf[0],
            degraded_since_epoch: rd_u64(1),
            dropped_records: rd_u64(9),
            dropped_bytes: rd_u64(17),
            last_probe_epoch: rd_u64(25),
            episode_count: rd_u64(33),
        })
    }
}

/// Pre-allocated 256-byte status file updated strictly via `pwrite` at offset 0.
pub struct StatusFile {
    file: File,
    pub path: PathBuf,
}

impl StatusFile {
    pub fn open_prealloc(path: impl Into<PathBuf>) -> std::io::Result<Self> {
        let path = path.into();
        if let Some(parent) = path.parent() {
            if !parent.as_os_str().is_empty() {
                let _ = std::fs::create_dir_all(parent);
            }
        }
        let file = OpenOptions::new()
            .create(true)
            .read(true)
            .write(true)
            .open(&path)?;
        let len = file.metadata()?.len();
        if len != STATUS_FILE_LEN as u64 {
            file.set_len(STATUS_FILE_LEN as u64)?;
            let zeros = [0u8; STATUS_FILE_LEN];
            file.write_all_at(&zeros, 0)?;
            let _ = file.sync_all();
        }
        Ok(Self { file, path })
    }

    /// Update status at offset 0 using `pwrite` (no block allocation).
    /// Errors are ignored so status updates never crash the follower.
    pub fn write(&self, rec: &StatusRecord) {
        let buf = rec.encode();
        let _ = self.file.write_all_at(&buf, 0);
    }

    #[cfg(test)]
    pub fn read(&self) -> std::io::Result<StatusRecord> {
        let mut buf = [0u8; STATUS_FILE_LEN];
        self.file.read_exact_at(&mut buf, 0)?;
        StatusRecord::decode(&buf).ok_or_else(|| {
            std::io::Error::new(std::io::ErrorKind::InvalidData, "short status record")
        })
    }
}

/// Write an alert message to `/tmp` (a separate filesystem from the tape store)
/// and to the non-panicking log sink. Never panics.
pub fn fire_disk_alert(alert_path: &Path, msg: &str) {
    log_err(msg);
    if let Ok(mut f) = OpenOptions::new()
        .create(true)
        .append(true)
        .open(alert_path)
    {
        let _ = writeln!(f, "{msg}");
        let _ = f.flush();
    }
}

fn is_rotated_uncompressed(name: &str) -> bool {
    // Matches <anything>.<YYYYMMDDTHHMMSSZ>.jsonl
    if !name.ends_with(".jsonl") {
        return false;
    }
    let prefix = &name[..name.len() - 6];
    extract_utc_stamp(prefix).is_some()
}

fn is_rotated_compressed(name: &str) -> bool {
    if !name.ends_with(".jsonl.gz") {
        return false;
    }
    let prefix = &name[..name.len() - 9];
    extract_utc_stamp(prefix).is_some()
}

fn extract_utc_stamp(s: &str) -> Option<&str> {
    let dot = s.rfind('.')?;
    let stamp = &s[dot + 1..];
    let b = stamp.as_bytes();
    if b.len() != 16 || b[8] != b'T' || b[15] != b'Z' {
        return None;
    }
    if !b[..8].iter().all(|c| c.is_ascii_digit())
        || !b[9..15].iter().all(|c| c.is_ascii_digit())
    {
        return None;
    }
    Some(stamp)
}

fn is_protected_name(name: &str) -> bool {
    if name == "pos.json"
        || name == "state.json"
        || name == "bestbook_board.base"
        || name == "bestbook_board.delta"
        || name == "bestbook_books.jsonl"
        || name == "bestbook_books_nba.jsonl"
        || name == "witness_status.bin"
        || name.starts_with("bestbook_stream")
    {
        return true;
    }
    false
}

fn journal_reclaim(shadow_dir: &Path, line: &str) {
    log_err(line);
    let jpath = shadow_dir.join("reclaim_journal.jsonl");
    if let Ok(mut f) = OpenOptions::new().create(true).append(true).open(jpath) {
        let _ = writeln!(f, "{line}");
    }
}

pub struct ReclaimReport {
    pub deleted_files: usize,
    pub freed_bytes: u64,
}

/// In-process bounded janitor reclaim (Item 4):
///   1. stale `*.tmp` files in `tape_dirs` and `shadow_dir`
///   2. uncompressed rotations whose `.gz` sibling exists
///   3. oldest compressed rotations while total tape bytes > `cap_bytes`
/// Never touches live tape paths, current targets, stream files, pos/state,
/// or board base/delta.
pub fn janitor_reclaim(
    tape_dirs: &[PathBuf],
    shadow_dir: &Path,
    protected_paths: &[PathBuf],
    cap_bytes: u64,
    tmp_min_age_s: u64,
) -> ReclaimReport {
    let mut deleted = 0usize;
    let mut freed = 0u64;
    let now = SystemTime::now();
    let now_epoch = now
        .duration_since(UNIX_EPOCH)
        .unwrap_or_default()
        .as_secs();

    let is_protected = |p: &Path| -> bool {
        if let Some(name) = p.file_name().and_then(|n| n.to_str()) {
            if is_protected_name(name) {
                return true;
            }
        }
        protected_paths.iter().any(|pp| pp == p)
    };

    // Deduplicate dirs to scan for .tmp files.
    let mut all_dirs: Vec<PathBuf> = tape_dirs.to_vec();
    if !all_dirs.iter().any(|d| d == shadow_dir) {
        all_dirs.push(shadow_dir.to_path_buf());
    }

    // 1. Stale *.tmp files in tape dirs and shadow dir.
    for dir in &all_dirs {
        let Ok(rd) = std::fs::read_dir(dir) else {
            continue;
        };
        for entry in rd.flatten() {
            if deleted >= MAX_RECLAIM_DELETIONS {
                break;
            }
            let p = entry.path();
            let name = entry.file_name().to_string_lossy().into_owned();
            if !name.ends_with(".tmp") || is_protected(&p) {
                continue;
            }
            let Ok(meta) = entry.metadata() else {
                continue;
            };
            if !meta.is_file() {
                continue;
            }
            if tmp_min_age_s > 0 {
                let age = meta
                    .modified()
                    .ok()
                    .and_then(|m| now.duration_since(m).ok())
                    .map(|d| d.as_secs())
                    .unwrap_or(0);
                if age < tmp_min_age_s {
                    continue;
                }
            }
            let len = meta.len();
            if std::fs::remove_file(&p).is_ok() {
                deleted += 1;
                freed = freed.saturating_add(len);
                journal_reclaim(
                    shadow_dir,
                    &format!(
                        "{{\"ts\": {now_epoch}, \"action\": \"delete_tmp\", \"path\": \"{}\", \"bytes\": {len}}}",
                        p.display()
                    ),
                );
            }
        }
    }

    // 2. Uncompressed rotations whose compressed `.gz` twin exists.
    for dir in tape_dirs {
        let Ok(rd) = std::fs::read_dir(dir) else {
            continue;
        };
        for entry in rd.flatten() {
            if deleted >= MAX_RECLAIM_DELETIONS {
                break;
            }
            let p = entry.path();
            let name = entry.file_name().to_string_lossy().into_owned();
            if !is_rotated_uncompressed(&name) || is_protected(&p) {
                continue;
            }
            let twin = PathBuf::from(format!("{}.gz", p.display()));
            if !twin.exists() {
                continue;
            }
            let len = entry.metadata().map(|m| m.len()).unwrap_or(0);
            let twin_len = std::fs::metadata(&twin).map(|m| m.len()).unwrap_or(0);
            if twin_len == 0 {
                continue;
            }
            if std::fs::remove_file(&p).is_ok() {
                deleted += 1;
                freed = freed.saturating_add(len);
                journal_reclaim(
                    shadow_dir,
                    &format!(
                        "{{\"ts\": {now_epoch}, \"action\": \"delete_verified_twin\", \"path\": \"{}\", \"bytes\": {len}}}",
                        p.display()
                    ),
                );
            }
        }
    }

    // 3. Oldest compressed rotations while total tape bytes exceed cap.
    let mut total_bytes = 0u64;
    let mut gz_rolls: Vec<(String, PathBuf, u64)> = Vec::new();
    for dir in tape_dirs {
        let Ok(rd) = std::fs::read_dir(dir) else {
            continue;
        };
        for entry in rd.flatten() {
            let p = entry.path();
            let Ok(meta) = entry.metadata() else {
                continue;
            };
            if !meta.is_file() {
                continue;
            }
            let len = meta.len();
            total_bytes = total_bytes.saturating_add(len);
            let name = entry.file_name().to_string_lossy().into_owned();
            if is_rotated_compressed(&name) && !is_protected(&p) {
                let prefix = &name[..name.len() - 9];
                if let Some(stamp) = extract_utc_stamp(prefix) {
                    gz_rolls.push((stamp.to_string(), p, len));
                }
            }
        }
    }
    if total_bytes > cap_bytes {
        gz_rolls.sort_by(|a, b| a.0.cmp(&b.0).then_with(|| a.1.cmp(&b.1)));
        for (stamp, p, len) in gz_rolls {
            if total_bytes <= cap_bytes || deleted >= MAX_RECLAIM_DELETIONS {
                break;
            }
            if std::fs::remove_file(&p).is_ok() {
                total_bytes = total_bytes.saturating_sub(len);
                deleted += 1;
                freed = freed.saturating_add(len);
                journal_reclaim(
                    shadow_dir,
                    &format!(
                        "{{\"ts\": {now_epoch}, \"action\": \"delete_old_gz\", \"stamp\": \"{stamp}\", \"path\": \"{}\", \"bytes\": {len}, \"total_after\": {total_bytes}}}",
                        p.display()
                    ),
                );
            }
        }
    }

    ReclaimReport {
        deleted_files: deleted,
        freed_bytes: freed,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn status_file_fixed_layout_round_trip() {
        let path = std::env::temp_dir().join(format!(
            "bestbook_witness_status_test_{}.bin",
            std::process::id()
        ));
        let _ = std::fs::remove_file(&path);
        let sf = StatusFile::open_prealloc(&path).unwrap();
        assert_eq!(std::fs::metadata(&path).unwrap().len(), STATUS_FILE_LEN as u64);

        let rec = StatusRecord {
            state: STATUS_DEGRADED_DISK_FULL,
            degraded_since_epoch: 1_798_500_000,
            dropped_records: 42,
            dropped_bytes: 12_345,
            last_probe_epoch: 1_798_500_005,
            episode_count: 3,
        };
        sf.write(&rec);
        let got = sf.read().unwrap();
        assert_eq!(got, rec);

        // Verify raw trailing padding is zeroed.
        let raw = std::fs::read(&path).unwrap();
        assert_eq!(raw.len(), STATUS_FILE_LEN);
        assert!(raw[41..].iter().all(|&b| b == 0));

        let _ = std::fs::remove_file(&path);
    }

    #[test]
    fn janitor_reclaim_respects_order_and_protections() {
        let dir = std::env::temp_dir().join(format!(
            "bestbook_janitor_test_{}",
            std::process::id()
        ));
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(&dir).unwrap();

        let tape_dir = dir.join("tapes");
        let shadow_dir = dir.join("shadow");
        std::fs::create_dir_all(&tape_dir).unwrap();
        std::fs::create_dir_all(&shadow_dir).unwrap();

        let live = tape_dir.join("bestbook_books.jsonl");
        let pos = shadow_dir.join("pos.json");
        let base = shadow_dir.join("bestbook_board.base");
        let delta = shadow_dir.join("bestbook_board.delta");
        let tmp = tape_dir.join("old.tmp");
        let raw_rot = tape_dir.join("bestbook_books.jsonl.20261229T010000Z.jsonl");
        let gz_old = tape_dir.join("bestbook_books.jsonl.20261229T010000Z.jsonl.gz");
        let gz_new = tape_dir.join("bestbook_books.jsonl.20261229T020000Z.jsonl.gz");

        std::fs::write(&live, vec![b'L'; 10]).unwrap();
        std::fs::write(&pos, b"{}").unwrap();
        std::fs::write(&base, b"base").unwrap();
        std::fs::write(&delta, b"delta").unwrap();
        std::fs::write(&tmp, vec![b'T'; 100]).unwrap();
        std::fs::write(&raw_rot, vec![b'R'; 200]).unwrap();
        std::fs::write(&gz_old, vec![b'1'; 300]).unwrap();
        std::fs::write(&gz_new, vec![b'2'; 300]).unwrap();

        let report = janitor_reclaim(
            &[tape_dir],
            &shadow_dir,
            std::slice::from_ref(&live),
            350, // Forces deleting gz_old (leaving gz_new + live = 310 <= 350).
            0,
        );
        assert_eq!(report.deleted_files, 3);
        assert!(!tmp.exists());
        assert!(!raw_rot.exists());
        assert!(!gz_old.exists());
        assert!(gz_new.exists());
        assert!(live.exists());
        assert!(pos.exists());
        assert!(base.exists());
        assert!(delta.exists());

        let _ = std::fs::remove_dir_all(&dir);
    }
}
