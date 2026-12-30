//! Base-plus-delta board-cache persistence (OPS-232 Build 1, Item 2).
//!
//! Replaces recurring full-JSON cache rewrites on the follow path with:
//!   - `bestbook_board.base`: zstd-compressed stream containing magic
//!     `BBWB1`, format version, JSON metadata header (pos, live, seq,
//!     books, built_utc), line count, and length-prefixed `(line_id,
//!     line_cache_text)` entries.
//!   - `bestbook_board.delta`: append-only log of CRC32-protected records
//!     (upsert, tombstone, and trailing commit/meta record per flush).
//!     A torn tail from kill -9 is detected via CRC32 and truncated at
//!     the last committed record boundary without losing the base.
//!
//! Legacy JSON cache (`bestbook_state_cache.json`) load/save in
//! `board_cache.rs` remains for migration and `cache-export`.

use std::fs::{File, OpenOptions};
use std::io::{BufReader, BufWriter, Read, Write};
use std::path::{Path, PathBuf};
use std::rc::Rc;
use std::time::{Instant, SystemTime};

use crate::board_cache::{iso_utc, line_cache_text, LoadOutcome, BOARD_CACHE_MAX_AGE_S};
use crate::model::{BoardState, Line};
use crate::value::{from_sj, py_dumps, PyKey, Value};

pub const BASE_FILE: &str = "bestbook_board.base";
pub const DELTA_FILE: &str = "bestbook_board.delta";
pub const MAGIC: &[u8; 5] = b"BBWB1";
pub const FORMAT_VERSION: u32 = 1;
/// Delta compaction threshold: 64 MiB.
pub const DELTA_COMPACT_BYTES: u64 = 64 * 1024 * 1024;
/// Follow-path delta flush cadence: 30 s.
pub const DELTA_FLUSH_S: f64 = 30.0;

const TAG_UPSERT: u8 = 1;
const TAG_TOMBSTONE: u8 = 2;
const TAG_COMMIT: u8 = 3;

/// Standard IEEE CRC32 (polynomial 0xEDB88320, reflected).
pub fn crc32_update(mut crc: u32, data: &[u8]) -> u32 {
    for &b in data {
        crc ^= b as u32;
        for _ in 0..8 {
            let mask = (crc & 1).wrapping_neg();
            crc = (crc >> 1) ^ (0xEDB8_8320 & mask);
        }
    }
    crc
}

pub fn crc32_finish(crc: u32) -> u32 {
    !crc
}

pub fn base_path_in(dir: &Path) -> PathBuf {
    dir.join(BASE_FILE)
}

pub fn delta_path_in(dir: &Path) -> PathBuf {
    dir.join(DELTA_FILE)
}

/// Given either a directory or a `.base` file path, return `(base_path, delta_path)`.
pub fn resolve_store_paths(path: &Path) -> (PathBuf, PathBuf) {
    if path.is_dir() {
        return (base_path_in(path), delta_path_in(path));
    }
    if path.extension().and_then(|s| s.to_str()) == Some("base") {
        let delta = path.with_extension("delta");
        return (path.to_path_buf(), delta);
    }
    (base_path_in(path), delta_path_in(path))
}

pub struct BaseSaveStats {
    pub total_s: f64,
    pub bytes: u64,
    pub lines: usize,
}

pub struct DeltaFlushStats {
    pub total_ms: f64,
    pub records: usize,
    pub tombstones: usize,
    pub bytes_appended: u64,
    pub delta_size: u64,
    pub compacted: bool,
}

pub struct StoreLoadInfo {
    pub outcome: LoadOutcome,
    pub truncated_delta_bytes: u64,
    pub replayed_records: usize,
}

fn encode_header_json(state: &BoardState, pos: &Value) -> String {
    let mut s = String::with_capacity(256);
    s.push_str("{\"pos\": ");
    py_dumps(pos, &mut s);
    s.push_str(", \"live\": ");
    py_dumps(&state.live, &mut s);
    s.push_str(", \"seq\": ");
    py_dumps(&state.seq, &mut s);
    s.push_str(", \"books\": ");
    py_dumps(&Value::Object(state.books.clone()), &mut s);
    s.push_str(", \"built_utc\": ");
    py_dumps(&Value::str_of(&iso_utc(SystemTime::now())), &mut s);
    s.push('}');
    s
}

fn apply_header_meta(state: &mut BoardState, meta: &Value) -> Option<(Value, String)> {
    let pos = meta.get_or_null("pos");
    let pos_key = match pos.get_or_null("key") {
        Value::Str(s) => s.to_string(),
        _ => return None,
    };
    if let Some(live) = meta.get_ref("live") {
        state.live = live.clone();
    }
    if let Some(seq) = meta.get_ref("seq") {
        state.seq = seq.clone();
    }
    if let Some(Value::Object(pairs)) = meta.get_ref("books") {
        state.books = pairs.clone();
    }
    Some((pos, pos_key))
}

fn key_string(k: &PyKey, line: &Line) -> String {
    match k {
        PyKey::Str(s) => s.to_string(),
        _ => {
            let mut s = String::new();
            py_dumps(&line.id, &mut s);
            s
        }
    }
}

/// Write a full zstd-compressed base snapshot atomically (`.tmp` + rename).
pub fn save_base(
    state: &BoardState,
    pos: &Value,
    base_path: &Path,
) -> std::io::Result<BaseSaveStats> {
    let t0 = Instant::now();
    if let Some(parent) = base_path.parent() {
        if !parent.as_os_str().is_empty() {
            std::fs::create_dir_all(parent)?;
        }
    }
    let tmp = base_path.with_extension("base.tmp");
    {
        let file = File::create(&tmp)?;
        let bw = BufWriter::with_capacity(1 << 20, file);
        let mut enc = zstd::stream::write::Encoder::new(bw, 1)?;
        enc.write_all(MAGIC)?;
        enc.write_all(&FORMAT_VERSION.to_le_bytes())?;
        let header = encode_header_json(state, pos);
        let hb = header.as_bytes();
        enc.write_all(&(hb.len() as u32).to_le_bytes())?;
        enc.write_all(hb)?;
        let count = state.lines.len() as u64;
        enc.write_all(&count.to_le_bytes())?;

        let mut scratch = String::new();
        for (k, line) in state.lines.iter() {
            let id = key_string(k, line);
            let idb = id.as_bytes();
            scratch.clear();
            line_cache_text(line, &mut scratch);
            let pb = scratch.as_bytes();
            enc.write_all(&(idb.len() as u32).to_le_bytes())?;
            enc.write_all(idb)?;
            enc.write_all(&(pb.len() as u32).to_le_bytes())?;
            enc.write_all(pb)?;
        }
        let mut bw = enc.finish()?;
        bw.flush()?;
        bw.get_ref().sync_all()?;
    }
    std::fs::rename(&tmp, base_path)?;
    let bytes = std::fs::metadata(base_path).map(|m| m.len()).unwrap_or(0);
    Ok(BaseSaveStats {
        total_s: t0.elapsed().as_secs_f64(),
        bytes,
        lines: state.lines.len(),
    })
}

/// Truncate or create an empty delta file at `len`.
pub fn truncate_delta(delta_path: &Path, len: u64) -> std::io::Result<()> {
    let f = OpenOptions::new()
        .create(true)
        .write(true)
        .open(delta_path)?;
    f.set_len(len)?;
    f.sync_all()?;
    Ok(())
}

/// Write a single CRC32-framed delta record. Returns total bytes written.
fn write_delta_record(
    w: &mut impl Write,
    tag: u8,
    id: &[u8],
    payload: &[u8],
) -> std::io::Result<u64> {
    let id_len = id.len() as u32;
    let payload_len = payload.len() as u32;
    let id_len_b = id_len.to_le_bytes();
    let pl_len_b = payload_len.to_le_bytes();
    let mut crc = !0u32;
    crc = crc32_update(crc, &[tag]);
    crc = crc32_update(crc, &id_len_b);
    crc = crc32_update(crc, &pl_len_b);
    crc = crc32_update(crc, id);
    crc = crc32_update(crc, payload);
    let crc_b = crc32_finish(crc).to_le_bytes();

    w.write_all(&[tag])?;
    w.write_all(&id_len_b)?;
    w.write_all(&pl_len_b)?;
    w.write_all(id)?;
    w.write_all(payload)?;
    w.write_all(&crc_b)?;
    Ok(1 + 4 + 4 + id.len() as u64 + payload.len() as u64 + 4)
}

/// Flush dirty lines from `state` to the delta log (or write the base if
/// absent), draining `state.dirty`. If the delta exceeds `compact_threshold`
/// (or `force_compact` is true), rewrites the base and truncates the delta to 0.
pub fn flush_delta(
    state: &mut BoardState,
    pos: &Value,
    base_path: &Path,
    delta_path: &Path,
    compact_threshold: u64,
    force_compact: bool,
) -> std::io::Result<DeltaFlushStats> {
    let t0 = Instant::now();
    if !base_path.exists() {
        let st = save_base(state, pos, base_path)?;
        truncate_delta(delta_path, 0)?;
        state.dirty.clear();
        return Ok(DeltaFlushStats {
            total_ms: t0.elapsed().as_secs_f64() * 1000.0,
            records: st.lines,
            tombstones: 0,
            bytes_appended: st.bytes,
            delta_size: 0,
            compacted: true,
        });
    }

    let dirty_keys = state.drain_dirty();
    let mut upserts = 0usize;
    let mut tombstones = 0usize;
    let mut bytes_appended = 0u64;

    if !dirty_keys.is_empty() || force_compact {
        let file = OpenOptions::new()
            .create(true)
            .append(true)
            .open(delta_path)?;
        let mut w = BufWriter::with_capacity(256 * 1024, file);
        let mut scratch = String::new();
        for k in &dirty_keys {
            match state.lines.get(k) {
                Some(line) => {
                    let id = key_string(k, line);
                    scratch.clear();
                    line_cache_text(line, &mut scratch);
                    bytes_appended +=
                        write_delta_record(&mut w, TAG_UPSERT, id.as_bytes(), scratch.as_bytes())?;
                    upserts += 1;
                }
                None => {
                    if let PyKey::Str(s) = k {
                        bytes_appended +=
                            write_delta_record(&mut w, TAG_TOMBSTONE, s.as_bytes(), &[])?;
                        tombstones += 1;
                    }
                }
            }
        }
        // Trailing COMMIT record binds the batch to `pos`, `live`, `seq`, `books`.
        let meta = encode_header_json(state, pos);
        bytes_appended += write_delta_record(&mut w, TAG_COMMIT, &[], meta.as_bytes())?;
        w.flush()?;
        // Delta records are CRC-framed and load truncates a torn tail to the
        // last valid COMMIT, so per-flush sync_data buys only power-loss
        // durability the design does not require while costing seconds per
        // flush on this disk.
    }

    let mut delta_size = std::fs::metadata(delta_path).map(|m| m.len()).unwrap_or(0);
    let mut compacted = false;
    if force_compact || delta_size > compact_threshold {
        save_base(state, pos, base_path)?;
        truncate_delta(delta_path, 0)?;
        delta_size = 0;
        compacted = true;
    }

    Ok(DeltaFlushStats {
        total_ms: t0.elapsed().as_secs_f64() * 1000.0,
        records: upserts + tombstones,
        tombstones,
        bytes_appended,
        delta_size,
        compacted,
    })
}

fn read_u32_le(r: &mut impl Read) -> std::io::Result<u32> {
    let mut buf = [0u8; 4];
    r.read_exact(&mut buf)?;
    Ok(u32::from_le_bytes(buf))
}

fn read_u64_le(r: &mut impl Read) -> std::io::Result<u64> {
    let mut buf = [0u8; 8];
    r.read_exact(&mut buf)?;
    Ok(u64::from_le_bytes(buf))
}

fn newest_mtime(base_path: &Path, delta_path: &Path) -> Option<SystemTime> {
    let bm = std::fs::metadata(base_path).ok()?.modified().ok()?;
    let dm = std::fs::metadata(delta_path)
        .ok()
        .and_then(|m| m.modified().ok());
    Some(match dm {
        Some(d) if d > bm => d,
        _ => bm,
    })
}

fn load_base_only(base_path: &Path) -> Result<(BoardState, Value, String), String> {
    let file = File::open(base_path).map_err(|e| format!("open base: {e}"))?;
    let br = BufReader::with_capacity(1 << 20, file);
    let mut dec = zstd::stream::read::Decoder::new(br)
        .map_err(|e| format!("zstd init: {e}"))?;

    let mut magic = [0u8; 5];
    dec.read_exact(&mut magic)
        .map_err(|e| format!("base magic: {e}"))?;
    if &magic != MAGIC {
        return Err("base magic mismatch".to_string());
    }
    let ver = read_u32_le(&mut dec).map_err(|e| format!("base version: {e}"))?;
    if ver != FORMAT_VERSION {
        return Err(format!("unsupported base version: {ver}"));
    }
    let header_len = read_u32_le(&mut dec).map_err(|e| format!("base header len: {e}"))? as usize;
    let mut header_buf = vec![0u8; header_len];
    dec.read_exact(&mut header_buf)
        .map_err(|e| format!("base header: {e}"))?;
    let header_sj: serde_json::Value =
        serde_json::from_slice(&header_buf).map_err(|e| format!("base header json: {e}"))?;
    let header_val = from_sj(header_sj);

    let mut state = BoardState::default();
    let (pos, pos_key) = apply_header_meta(&mut state, &header_val)
        .ok_or_else(|| "base missing valid pos".to_string())?;

    let count = read_u64_le(&mut dec).map_err(|e| format!("base count: {e}"))?;
    let mut id_buf = Vec::new();
    let mut pl_buf = Vec::new();
    for i in 0..count {
        let id_len =
            read_u32_le(&mut dec).map_err(|e| format!("base line {i} id_len: {e}"))? as usize;
        id_buf.resize(id_len, 0);
        dec.read_exact(&mut id_buf)
            .map_err(|e| format!("base line {i} id: {e}"))?;
        let id = std::str::from_utf8(&id_buf)
            .map_err(|e| format!("base line {i} id utf8: {e}"))?;

        let pl_len =
            read_u32_le(&mut dec).map_err(|e| format!("base line {i} pl_len: {e}"))? as usize;
        pl_buf.resize(pl_len, 0);
        dec.read_exact(&mut pl_buf)
            .map_err(|e| format!("base line {i} payload: {e}"))?;
        let sj: serde_json::Value = serde_json::from_slice(&pl_buf)
            .map_err(|e| format!("base line {i} ({id}) json: {e}"))?;
        let line = Line::from_sj(&sj);
        state.lines.insert(PyKey::Str(Rc::from(id)), line);
    }
    Ok((state, pos, pos_key))
}

enum DeltaOp {
    Upsert(String, Rc<Line>),
    Tombstone(String),
}

/// Read and replay `delta_path` over `state`.
/// Returns `(final_pos, final_pos_key, replayed_records, truncated_bytes)`.
/// Any torn or corrupt record stops replay and truncates the delta file to the
/// end of the last committed batch (leaving `base` completely intact).
fn replay_delta(
    delta_path: &Path,
    state: &mut BoardState,
    base_pos: Value,
    base_pos_key: String,
) -> (Value, String, usize, u64) {
    let file_len = match std::fs::metadata(delta_path) {
        Ok(m) => m.len(),
        Err(_) => return (base_pos, base_pos_key, 0, 0),
    };
    if file_len == 0 {
        return (base_pos, base_pos_key, 0, 0);
    }
    let file = match File::open(delta_path) {
        Ok(f) => f,
        Err(_) => return (base_pos, base_pos_key, 0, 0),
    };
    let mut r = BufReader::with_capacity(256 * 1024, file);
    let mut offset = 0u64;
    let mut last_committed_end = 0u64;
    let mut pending: Vec<DeltaOp> = Vec::new();
    let mut pos = base_pos;
    let mut pos_key = base_pos_key;
    let mut replayed = 0usize;
    let mut id_buf = Vec::new();
    let mut pl_buf = Vec::new();

    let mut hdr = [0u8; 9];
    loop {
        if offset >= file_len {
            break;
        }
        // Read 9-byte header: tag (1) + id_len (4) + payload_len (4).
        if r.read_exact(&mut hdr).is_err() {
            break;
        }
        let tag = hdr[0];
        let id_len = u32::from_le_bytes([hdr[1], hdr[2], hdr[3], hdr[4]]) as usize;
        let pl_len = u32::from_le_bytes([hdr[5], hdr[6], hdr[7], hdr[8]]) as usize;
        let rec_bytes = 9u64
            .saturating_add(id_len as u64)
            .saturating_add(pl_len as u64)
            .saturating_add(4);
        if offset.saturating_add(rec_bytes) > file_len {
            // Truncated record at tail.
            break;
        }
        if !matches!(tag, TAG_UPSERT | TAG_TOMBSTONE | TAG_COMMIT) {
            break;
        }
        id_buf.resize(id_len, 0);
        if r.read_exact(&mut id_buf).is_err() {
            break;
        }
        pl_buf.resize(pl_len, 0);
        if r.read_exact(&mut pl_buf).is_err() {
            break;
        }
        let mut crc_buf = [0u8; 4];
        if r.read_exact(&mut crc_buf).is_err() {
            break;
        }
        let want_crc = u32::from_le_bytes(crc_buf);
        let mut crc = !0u32;
        crc = crc32_update(crc, &hdr);
        crc = crc32_update(crc, &id_buf);
        crc = crc32_update(crc, &pl_buf);
        let got_crc = crc32_finish(crc);
        if got_crc != want_crc {
            break;
        }
        offset += rec_bytes;

        match tag {
            TAG_UPSERT => {
                let id = match std::str::from_utf8(&id_buf) {
                    Ok(s) => s.to_string(),
                    Err(_) => break,
                };
                let sj: serde_json::Value = match serde_json::from_slice(&pl_buf) {
                    Ok(v) => v,
                    Err(_) => break,
                };
                pending.push(DeltaOp::Upsert(id, Line::from_sj(&sj)));
            }
            TAG_TOMBSTONE => {
                let id = match std::str::from_utf8(&id_buf) {
                    Ok(s) => s.to_string(),
                    Err(_) => break,
                };
                pending.push(DeltaOp::Tombstone(id));
            }
            TAG_COMMIT => {
                let sj: serde_json::Value = match serde_json::from_slice(&pl_buf) {
                    Ok(v) => v,
                    Err(_) => break,
                };
                let meta = from_sj(sj);
                let Some((new_pos, new_pos_key)) = apply_header_meta(state, &meta) else {
                    break;
                };
                for op in pending.drain(..) {
                    match op {
                        DeltaOp::Upsert(id, line) => {
                            state
                                .lines
                                .insert(PyKey::Str(Rc::from(id.as_str())), line);
                        }
                        DeltaOp::Tombstone(id) => {
                            state
                                .lines
                                .shift_remove(&PyKey::Str(Rc::from(id.as_str())));
                        }
                    }
                    replayed += 1;
                }
                pos = new_pos;
                pos_key = new_pos_key;
                last_committed_end = offset;
            }
            _ => break,
        }
    }

    let truncated_bytes = file_len.saturating_sub(last_committed_end);
    if truncated_bytes > 0 {
        let _ = truncate_delta(delta_path, last_committed_end);
    }
    (pos, pos_key, replayed, truncated_bytes)
}

/// Load a base+delta store with legacy doubt semantics:
/// - age judged by newest mtime of base and delta (> BOARD_CACHE_MAX_AGE_S -> Ignored)
/// - corrupt base -> Ignored
/// - corrupt/torn delta tail -> truncated to last committed record; base preserved
/// - pos segment rotated away -> Ignored
pub fn load_store(
    base_path: &Path,
    delta_path: &Path,
    tape_keys: &[String],
) -> StoreLoadInfo {
    let mtime = match newest_mtime(base_path, delta_path) {
        Some(t) => t,
        None => {
            return StoreLoadInfo {
                outcome: LoadOutcome::Ignored("base missing".to_string()),
                truncated_delta_bytes: 0,
                replayed_records: 0,
            }
        }
    };
    let age = SystemTime::now()
        .duration_since(mtime)
        .map(|d| d.as_secs_f64())
        .unwrap_or(0.0);
    if age > BOARD_CACHE_MAX_AGE_S {
        return StoreLoadInfo {
            outcome: LoadOutcome::Ignored(format!("{age:.0}s old")),
            truncated_delta_bytes: 0,
            replayed_records: 0,
        };
    }

    let (mut state, base_pos, base_pos_key) = match load_base_only(base_path) {
        Ok(x) => x,
        Err(reason) => {
            return StoreLoadInfo {
                outcome: LoadOutcome::Ignored(reason),
                truncated_delta_bytes: 0,
                replayed_records: 0,
            }
        }
    };

    let (pos, pos_key, replayed_records, truncated_delta_bytes) =
        replay_delta(delta_path, &mut state, base_pos, base_pos_key);
    state.dirty.clear();

    if pos_key != "LIVE"
        && pos_key != "LIVE2"
        && !tape_keys.is_empty()
        && !tape_keys.iter().any(|k| k == &pos_key)
    {
        return StoreLoadInfo {
            outcome: LoadOutcome::Ignored(format!("cache segment {pos_key} rotated away")),
            truncated_delta_bytes,
            replayed_records,
        };
    }

    StoreLoadInfo {
        outcome: LoadOutcome::Loaded(state, pos),
        truncated_delta_bytes,
        replayed_records,
    }
}

/// Variant of `load_store` where an empty `tape_keys` slice still enforces the
/// rotated-away check (strict follow-path semantics).
pub fn load_store_strict(
    base_path: &Path,
    delta_path: &Path,
    tape_keys: &[String],
) -> StoreLoadInfo {
    let info = load_store(base_path, delta_path, tape_keys);
    if let LoadOutcome::Loaded(_, ref pos) = info.outcome {
        if let Value::Str(ref pos_key) = pos.get_or_null("key") {
            if pos_key.as_ref() != "LIVE"
                && pos_key.as_ref() != "LIVE2"
                && !tape_keys.iter().any(|k| k == pos_key.as_ref())
            {
                return StoreLoadInfo {
                    outcome: LoadOutcome::Ignored(format!(
                        "cache segment {pos_key} rotated away"
                    )),
                    truncated_delta_bytes: info.truncated_delta_bytes,
                    replayed_records: info.replayed_records,
                };
            }
        }
    }
    info
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::model::{Msg, Record};

    fn make_pos(key: &str, offset: u64, records: u64) -> Value {
        Value::Object(vec![
            ("key".to_string(), Value::str_of(key)),
            ("offset".to_string(), Value::Int(offset.to_string())),
            ("records".to_string(), Value::Int(records.to_string())),
        ])
    }

    fn apply_json(state: &mut BoardState, json: &str) {
        let sj: serde_json::Value = serde_json::from_str(json).unwrap();
        let rec = Record::from_sj(&sj);
        let _ = rec;
        let msg_sj = sj.get("msg").unwrap();
        let msg = Msg::from_sj(msg_sj);
        state.apply(&msg);
    }

    #[test]
    fn base_plus_delta_round_trip_with_tombstone_and_torn_tail() {
        let dir = std::env::temp_dir().join(format!(
            "bestbook_board_store_test_{}",
            std::process::id()
        ));
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(&dir).unwrap();
        let base = base_path_in(&dir);
        let delta = delta_path_in(&dir);

        let mut state = BoardState::default();
        apply_json(
            &mut state,
            r#"{"msg": {"type": "snapshot", "live": true, "seq": 1, "lines": [
                {"id": "L1", "event": "nba:X", "prices": [{"book": "dk", "side": "yes", "prob": 0.5, "line": "L1"}]},
                {"id": "L2", "event": "nba:X", "prices": []}
            ]}}"#,
        );
        let st_base = save_base(&state, &make_pos("LIVE", 100, 1), &base).unwrap();
        assert_eq!(st_base.lines, 2);
        state.dirty.clear();

        // Update L1 price, add L3, remove L2 (tombstone).
        apply_json(
            &mut state,
            r#"{"msg": {"type": "update", "live": true, "seq": 2,
                "removed": ["L2"],
                "lines": [{"id": "L3", "event": "nba:Y", "prices": []}],
                "prices": [{"book": "fd", "side": "no", "prob": 0.4, "line": "L1"}]
            }}"#,
        );
        assert!(state.dirty.contains(&PyKey::Str(Rc::from("L1"))));
        assert!(state.dirty.contains(&PyKey::Str(Rc::from("L2"))));
        assert!(state.dirty.contains(&PyKey::Str(Rc::from("L3"))));

        let df = flush_delta(
            &mut state,
            &make_pos("LIVE", 200, 2),
            &base,
            &delta,
            DELTA_COMPACT_BYTES,
            false,
        )
        .unwrap();
        assert_eq!(df.tombstones, 1);
        assert_eq!(df.records, 3);
        assert!(state.dirty.is_empty(), "dirty set must be drained on flush");
        let good_delta_len = std::fs::metadata(&delta).unwrap().len();

        // Simulate a kill -9 torn tail appended after the good commit.
        {
            let mut f = OpenOptions::new().append(true).open(&delta).unwrap();
            f.write_all(&[TAG_UPSERT, 2, 0, 0, 0, 5, 0, 0, 0, b'L', b'9', b'{', b'x'])
                .unwrap();
        }
        assert!(std::fs::metadata(&delta).unwrap().len() > good_delta_len);

        let info = load_store(&base, &delta, &[]);
        assert!(info.truncated_delta_bytes > 0);
        assert_eq!(
            std::fs::metadata(&delta).unwrap().len(),
            good_delta_len,
            "torn tail must be truncated to last committed boundary"
        );
        match info.outcome {
            LoadOutcome::Loaded(loaded, pos) => {
                assert_eq!(loaded.lines.len(), 2);
                assert!(loaded.lines.contains_key(&PyKey::Str(Rc::from("L1"))));
                assert!(!loaded.lines.contains_key(&PyKey::Str(Rc::from("L2"))));
                assert!(loaded.lines.contains_key(&PyKey::Str(Rc::from("L3"))));
                assert_eq!(loaded.lines[&PyKey::Str(Rc::from("L1"))].prices.borrow().len(), 2);
                match pos.get_or_null("offset") {
                    Value::Int(s) => assert_eq!(s, "200"),
                    other => panic!("unexpected offset: {other:?}"),
                }
            }
            LoadOutcome::Ignored(r) => panic!("expected Loaded, got Ignored({r})"),
        }

        // Compaction rewrites base and truncates delta to 0.
        let df2 = flush_delta(
            &mut state,
            &make_pos("LIVE", 300, 3),
            &base,
            &delta,
            DELTA_COMPACT_BYTES,
            true,
        )
        .unwrap();
        assert!(df2.compacted);
        assert_eq!(std::fs::metadata(&delta).unwrap().len(), 0);

        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn dirty_set_tracks_resync_and_removed_prices_and_corrupt_base_ignored() {
        let mut state = BoardState::default();
        apply_json(
            &mut state,
            r#"{"msg": {"type": "snapshot", "lines": [
                {"id": "A", "event": "nba:1", "prices": []},
                {"id": "B", "event": "nba:2", "prices": []}
            ]}}"#,
        );
        state.dirty.clear();
        apply_json(
            &mut state,
            r#"{"msg": {"type": "update", "removed_prices": [{"book": "dk", "side": "yes", "line": "A"}]}}"#,
        );
        assert!(state.dirty.contains(&PyKey::Str(Rc::from("A"))));
        assert!(!state.dirty.contains(&PyKey::Str(Rc::from("B"))));

        state.dirty.clear();
        apply_json(&mut state, r#"{"msg": {"type": "resync"}}"#);
        assert!(state.dirty.contains(&PyKey::Str(Rc::from("A"))));
        assert!(state.dirty.contains(&PyKey::Str(Rc::from("B"))));
        assert!(state.lines.is_empty());

        // Corrupt base -> Ignored.
        let dir = std::env::temp_dir().join(format!(
            "bestbook_board_corrupt_{}",
            std::process::id()
        ));
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(&dir).unwrap();
        let base = base_path_in(&dir);
        let delta = delta_path_in(&dir);
        std::fs::write(&base, b"not-a-valid-zstd-base").unwrap();
        let info = load_store(&base, &delta, &[]);
        assert!(matches!(info.outcome, LoadOutcome::Ignored(_)));
        let _ = std::fs::remove_dir_all(&dir);
    }
}
