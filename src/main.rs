//! bestbook-witness-rs: shadow-mode Rust port of the BestBook
//! normalized witness tape writer.
//!
//! Modes:
//!   replay  --mapping M --out-all A --out-nba B
//!            [--max-records N] [--skip-records N] -- FILE...
//!           Process recorded stream files (plain or .gz) from an
//!           empty board and write shadow tapes.
//!   follow  --stream-dir D --shadow-dir S --mapping M
//!            [--pos-json J] [--poll-ms N] [--max-polls N]
//!           Tail the live stream from a Python-shaped position,
//!           writing shadow tapes + pos/state under S. Never
//!           touches the live witness's paths.

mod board_cache;
mod board_store;
mod model;
mod raw;
mod value;
mod witness;

use std::io::{BufRead, BufReader, Read, Seek, SeekFrom};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};
use std::time::Instant;

use flate2::read::GzDecoder;

use model::Record;
use value::{from_sj, Value};
use witness::Witness;

static NONSTANDARD_SKIPS: AtomicU64 = AtomicU64::new(0);

pub(crate) fn note_nonstandard_skip() {
    let n = NONSTANDARD_SKIPS.fetch_add(1, Ordering::Relaxed) + 1;
    eprintln!(
        "NONSTANDARD_TOKEN_SKIP: count={n} (record skipped; Python would have processed it)"
    );
}

fn is_token_byte(b: u8) -> bool {
    b.is_ascii_alphanumeric() || matches!(b, b'_' | b'-' | b'+' | b'.')
}

/// Scan raw JSON bytes (called only on parse failure) for bare
/// `NaN`, `Infinity`, or `-Infinity` tokens outside JSON strings.
fn has_nonstandard_token(line: &[u8]) -> bool {
    let mut in_str = false;
    let mut escaped = false;
    let mut i = 0usize;
    while i < line.len() {
        let b = line[i];
        if in_str {
            if escaped {
                escaped = false;
            } else if b == b'\\' {
                escaped = true;
            } else if b == b'"' {
                in_str = false;
            }
            i += 1;
        } else if b == b'"' {
            in_str = true;
            i += 1;
        } else if is_token_byte(b) {
            let start = i;
            i += 1;
            while i < line.len() && is_token_byte(line[i]) {
                i += 1;
            }
            let tok = &line[start..i];
            if tok == b"NaN" || tok == b"Infinity" || tok == b"-Infinity" {
                return true;
            }
        } else {
            i += 1;
        }
    }
    false
}

fn parse_line(line: &[u8]) -> Option<Record> {
    match serde_json::from_slice::<raw::RawRecord<'_>>(line) {
        Ok(rr) => Some(Record::from_raw(&rr)),
        Err(_) => {
            if has_nonstandard_token(line) {
                note_nonstandard_skip();
            }
            None
        }
    }
}

fn cpu_seconds() -> f64 {
    // /proc/self/stat fields 14 (utime) + 15 (stime), clock ticks.
    if let Ok(s) = std::fs::read_to_string("/proc/self/stat") {
        if let Some(idx) = s.rfind(')') {
            let rest: Vec<&str> = s[idx + 2..].split_whitespace().collect();
            // rest[0] is field 3 (state); utime is field 14.
            if rest.len() > 12 {
                let ut: f64 = rest[11].parse().unwrap_or(0.0);
                let st: f64 = rest[12].parse().unwrap_or(0.0);
                return (ut + st) / 100.0; // CLK_TCK = 100 on Linux
            }
        }
    }
    0.0
}

fn resolve_roll_bytes(args: &[String]) -> u64 {
    if let Some(s) = get_arg(args, "--roll-bytes") {
        if let Ok(n) = s.parse::<u64>() {
            return n;
        }
        eprintln!("invalid --roll-bytes value: {s}");
        std::process::exit(2);
    }
    if let Ok(s) = std::env::var("WITNESS_ROLL_BYTES") {
        if let Ok(n) = s.parse::<u64>() {
            return n;
        }
    }
    witness::DEFAULT_ROLL_BYTES
}

fn run_replay(
    mapping: &str,
    out_all: &str,
    out_nba: &str,
    max_records: u64,
    skip_records: u64,
    roll_bytes: u64,
    files: &[String],
) -> std::io::Result<()> {
    let mut w = Witness::new_with_roll(mapping, out_all, out_nba, roll_bytes)?;
    let t0 = Instant::now();
    let mut records: u64 = 0;
    let mut skipped_parse: u64 = 0;
    let mut input_bytes: u64 = 0;
    let mut line = Vec::new();
    'outer: for path in files {
        let raw: Box<dyn Read> = if path.ends_with(".gz") {
            Box::new(GzDecoder::new(std::fs::File::open(path)?))
        } else {
            Box::new(std::fs::File::open(path)?)
        };
        let mut br = BufReader::with_capacity(1 << 20, raw);
        loop {
            line.clear();
            let n = br.read_until(b'\n', &mut line)?;
            if n == 0 {
                break;
            }
            input_bytes += n as u64;
            match parse_line(&line) {
                Some(rec) => {
                    records += 1;
                    if records <= skip_records {
                        continue;
                    }
                    w.process(&rec);
                    if max_records > 0 && records - skip_records >= max_records {
                        break 'outer;
                    }
                }
                None => skipped_parse += 1,
            }
        }
    }
    w.flush_outputs();
    let elapsed = t0.elapsed().as_secs_f64();
    let mb_s = (input_bytes as f64 / 1e6) / elapsed;
    println!(
        "{{\"records\": {}, \"skipped_parse\": {}, \"nonstandard_skips\": {}, \"input_bytes\": {}, \
         \"emitted\": {}, \"emitted_nba\": {}, \"lines_in_state\": {}, \
         \"elapsed_s\": {:.3}, \"input_mb_s\": {:.2}, \"cpu_s\": {:.2}}}",
        records,
        skipped_parse,
        NONSTANDARD_SKIPS.load(Ordering::Relaxed),
        input_bytes,
        w.emitted,
        w.emitted_nba,
        w.state.lines.len(),
        elapsed,
        mb_s,
        cpu_seconds()
    );
    Ok(())
}

// ---------------------------------------------------------- follow

#[derive(Clone)]
struct FollowPos {
    key: String,
    offset: u64,
    records: u64,
    live_seg: Option<String>,
}

fn seg_index(key: &str) -> Option<u64> {
    let i = key.find("seg")? + 3;
    let digits: String = key[i..]
        .chars()
        .take_while(|c| c.is_ascii_digit())
        .collect();
    if digits.is_empty() {
        None
    } else {
        digits.parse().ok()
    }
}

/// One segment series on disk: file stems of the form
/// `<prefix><index>.jsonl` (plain or .gz), index-ascending.
fn collect_series(
    dir: &Path,
    prefix: &str,
) -> Result<Vec<(String, PathBuf, bool)>, String> {
    let mut segs: crate::value::FxHashMap<String, (PathBuf, bool)> =
        crate::value::FxHashMap::default();
    let rd = std::fs::read_dir(dir).map_err(|e| e.to_string())?;
    for entry in rd.flatten() {
        let name = entry.file_name().to_string_lossy().into_owned();
        if !name.starts_with(prefix) {
            continue;
        }
        let is_gz = name.ends_with(".gz");
        let key = if is_gz {
            name[..name.len() - 3].to_string()
        } else {
            name.clone()
        };
        if !key.ends_with(".jsonl") {
            continue;
        }
        // Prefer the plain form, as tape_files does.
        if !segs.contains_key(&key) || !is_gz {
            segs.insert(key, (entry.path(), is_gz));
        }
    }
    let mut keys: Vec<String> = segs.keys().cloned().collect();
    for k in &keys {
        if seg_index(k).is_none() {
            return Err(format!("segment key without parseable index: {k}"));
        }
    }
    keys.sort_by_key(|k| seg_index(k).unwrap());
    let nums: Vec<u64> = keys.iter().map(|k| seg_index(k).unwrap()).collect();
    if nums.windows(2).any(|w| w[1] <= w[0]) {
        return Err("segment indices not strictly ascending".to_string());
    }
    let mut out: Vec<(String, PathBuf, bool)> = Vec::new();
    for k in keys {
        let (p, gz) = segs.remove(&k).unwrap();
        out.push((k, p, gz));
    }
    Ok(out)
}

/// bestbook_query.tape_files, for the follow reader, extended
/// for the OPS-235 Option B dual series: the v1 series
/// (bestbook_stream_seg*, tail bestbook_stream.jsonl = "LIVE")
/// followed in order by the v2 series (bestbook_stream2_seg*,
/// tail bestbook_stream2.jsonl = "LIVE2"). The order is the
/// cutover contract: the follower reads the v1 series to its
/// frozen end, then the v2 series from its start. The two
/// series have independent segment namespaces and independent
/// INV-01 high-water marks, so neither can collide with or
/// overwrite the other.
fn tape_files(dir: &Path) -> Result<Vec<(String, PathBuf, bool)>, String> {
    let mut out = collect_series(dir, "bestbook_stream_seg")?;
    let live = dir.join("bestbook_stream.jsonl");
    if live.exists() {
        out.push(("LIVE".to_string(), live, false));
    }
    out.extend(collect_series(dir, "bestbook_stream2_seg")?);
    let live2 = dir.join("bestbook_stream2.jsonl");
    if live2.exists() {
        out.push(("LIVE2".to_string(), live2, false));
    }
    Ok(out)
}

fn is_v2_key(key: &str) -> bool {
    key == "LIVE2" || key.starts_with("bestbook_stream2_seg")
}

fn next_seg_key(files: &[(String, PathBuf, bool)]) -> Option<String> {
    files
        .iter()
        .filter(|(k, _, _)| k != "LIVE" && !is_v2_key(k))
        .filter_map(|(k, _, _)| seg_index(k))
        .max()
        .map(|m| format!("bestbook_stream_seg{}.jsonl", m + 1))
}

fn next_v2_seg_key(files: &[(String, PathBuf, bool)]) -> Option<String> {
    files
        .iter()
        .filter(|(k, _, _)| is_v2_key(k) && k != "LIVE2")
        .filter_map(|(k, _, _)| seg_index(k))
        .max()
        .map(|m| format!("bestbook_stream2_seg{:06}.jsonl", m + 1))
}

fn pos_to_json(pos: &FollowPos) -> String {
    let live_seg = match &pos.live_seg {
        Some(s) => format!("\"{s}\""),
        None => "null".to_string(),
    };
    format!(
        "{{\"key\": \"{}\", \"offset\": {}, \"records\": {}, \"live_seg\": {}}}",
        pos.key, pos.offset, pos.records, live_seg
    )
}

/// The position as a cache-payload Value, key order matching
/// the dicts iter_records yields (key, offset, records, then
/// live_seg on live positions).
fn pos_to_value(pos: &FollowPos) -> Value {
    let mut pairs = vec![
        ("key".to_string(), Value::str_of(&pos.key)),
        ("offset".to_string(), Value::Int(pos.offset.to_string())),
        ("records".to_string(), Value::Int(pos.records.to_string())),
    ];
    if let Some(ls) = &pos.live_seg {
        pairs.push(("live_seg".to_string(), Value::str_of(ls)));
    }
    Value::Object(pairs)
}

fn pos_from_value(v: &Value) -> Option<FollowPos> {
    let key = match v.get_or_null("key") {
        Value::Str(k) => String::from(&*k),
        _ => return None,
    };
    let num = |name: &str| -> u64 {
        match v.get_or_null(name) {
            Value::Int(i) => i.parse().unwrap_or(0),
            Value::Float(f) => f as u64,
            _ => 0,
        }
    };
    let live_seg = match v.get_or_null("live_seg") {
        Value::Str(k) => Some(String::from(&*k)),
        _ => None,
    };
    Some(FollowPos {
        key,
        offset: num("offset"),
        records: num("records"),
        live_seg,
    })
}

fn pos_from_json(s: &str) -> Option<FollowPos> {
    let sj: serde_json::Value = serde_json::from_str(s).ok()?;
    let v = from_sj(sj);
    let key = match v.get_or_null("key") {
        Value::Str(k) => String::from(&*k),
        _ => return None,
    };
    let num = |name: &str| -> u64 {
        match v.get_or_null(name) {
            Value::Int(i) => i.parse().unwrap_or(0),
            Value::Float(f) => f as u64,
            _ => 0,
        }
    };
    let live_seg = match v.get_or_null("live_seg") {
        Value::Str(k) => Some(String::from(&*k)),
        _ => None,
    };
    Some(FollowPos {
        key,
        offset: num("offset"),
        records: num("records"),
        live_seg,
    })
}

struct Follower {
    stream_dir: PathBuf,
    shadow_dir: PathBuf,
    mapping: String,
    pos: FollowPos,
    w: Witness,
    skipped_parse: u64,
    /// Catch-up workers only: stop before opening this stream
    /// key, flush, save the board cache, and exit, so several
    /// shard followers can rendezvous at one segment boundary.
    stop_at: Option<String>,
    hit_stop: bool,
    /// Catch-up workers only: append a tape-slicing checkpoint
    /// line ("key offset all_bytes nba_bytes") at every flush
    /// checkpoint, so the merged run's rows can be sliced out of
    /// each shard tape at an arbitrary input position.
    ckpt_index: Option<PathBuf>,
}

impl Follower {
    /// One pass over the stream, mirroring one iter_records pass.
    fn poll(&mut self) -> std::io::Result<u64> {
        let files = match tape_files(&self.stream_dir) {
            Ok(f) => f,
            Err(e) => {
                eprintln!("[follow] tape_files: {e}");
                return Ok(0);
            }
        };
        if files.is_empty() {
            return Ok(0);
        }
        let keys: Vec<&str> = files.iter().map(|(k, _, _)| k.as_str()).collect();
        let mut start_key = self.pos.key.clone();
        let mut start_off = self.pos.offset;
        if start_key == "LIVE" {
            let mut resolved = false;
            if let Some(ls) = &self.pos.live_seg {
                if keys.contains(&ls.as_str()) {
                    start_key = ls.clone();
                    resolved = true;
                }
            }
            if !resolved {
                let live_size =
                    std::fs::metadata(self.stream_dir.join("bestbook_stream.jsonl"))
                        .map(|m| m.len())
                        .unwrap_or(0);
                let seg_keys: Vec<&&str> = keys
                    .iter()
                    .filter(|k| **k != "LIVE" && !is_v2_key(k))
                    .collect();
                if live_size < start_off && !seg_keys.is_empty() {
                    start_key = seg_keys[seg_keys.len() - 1].to_string();
                } else if live_size < start_off {
                    start_off = 0;
                }
            }
        }
        if start_key == "LIVE2" {
            // Mirror of the LIVE resolution, against the v2
            // series: the v2 tail rolled into the segment the
            // saved live_seg names, if that segment exists.
            let mut resolved = false;
            if let Some(ls) = &self.pos.live_seg {
                if keys.contains(&ls.as_str()) {
                    start_key = ls.clone();
                    resolved = true;
                }
            }
            if !resolved {
                let live_size =
                    std::fs::metadata(self.stream_dir.join("bestbook_stream2.jsonl"))
                        .map(|m| m.len())
                        .unwrap_or(0);
                let seg_keys: Vec<&&str> =
                    keys.iter().filter(|k| is_v2_key(k) && **k != "LIVE2").collect();
                if live_size < start_off && !seg_keys.is_empty() {
                    start_key = seg_keys[seg_keys.len() - 1].to_string();
                } else if live_size < start_off {
                    start_off = 0;
                }
            }
        }
        let start_idx = match keys.iter().position(|k| *k == start_key) {
            Some(i) => i,
            None => {
                start_off = 0;
                0
            }
        };
        let next_v1 = next_seg_key(&files);
        let next_v2 = next_v2_seg_key(&files);
        let mut total = self.pos.records;
        let mut processed = 0u64;
        let mut line = Vec::new();
        // Mid-poll checkpoints. A catch-up poll folds the whole
        // backlog in one pass; without these, pos/state are only
        // written when the poll completes, so the supervisor's
        // stale-output check cannot tell a busy catch-up from a
        // wedge (and on 2026-12-27/28 it killed the follower every
        // ~180 s because the saved pos key read "LIVE" while the
        // follower was in fact ~190 segments behind, livelocking
        // the catch-up: every restart re-folded the same backlog
        // and re-emitted it as duplicate tape). Every ~20 s of
        // fold: flush + write state (the supervisor's freshness
        // signal). Every ~180 s: also save the board cache, so a
        // restart mid-catch-up resumes warm at a recent position
        // instead of from an ignored (stale) cache and an old pos.
        // (Cadence cut from 600 s on 2026-12-28: a restart
        // rewinds to the last cache save, and 600 s of fold was
        // too much to keep re-folding through a restart loop.)
        let mut last_ckpt = Instant::now();
        let mut last_cache = Instant::now();
        for i in start_idx..files.len() {
            let (key, path, is_gz) = &files[i];
            if let Some(sa) = &self.stop_at {
                if key == sa {
                    self.hit_stop = true;
                    break;
                }
            }
            let off = if i == start_idx { start_off } else { 0 };
            let raw: Box<dyn Read> = if *is_gz {
                Box::new(GzDecoder::new(std::fs::File::open(path)?))
            } else {
                let mut f = std::fs::File::open(path)?;
                f.seek(SeekFrom::Start(off))?;
                Box::new(f)
            };
            let mut br = BufReader::with_capacity(1 << 20, raw);
            let mut cur_off = off;
            if *is_gz && off > 0 {
                // Uncompressed-byte offset: decompress and discard.
                let mut remaining = off;
                let mut buf = vec![0u8; 1 << 16];
                while remaining > 0 {
                    let want = remaining.min(buf.len() as u64) as usize;
                    match br.read(&mut buf[..want]) {
                        Ok(0) => break,
                        Ok(n) => remaining -= n as u64,
                        Err(e) => return Err(e),
                    }
                }
            }
            loop {
                line.clear();
                let n = br.read_until(b'\n', &mut line)?;
                if n == 0 {
                    break;
                }
                cur_off += n as u64;
                total += 1;
                match parse_line(&line) {
                    Some(rec) => {
                        self.w.process(&rec);
                        processed += 1;
                        self.pos = FollowPos {
                            key: key.clone(),
                            offset: cur_off,
                            records: total,
                            live_seg: if is_v2_key(key) {
                                next_v2.clone()
                            } else {
                                next_v1.clone()
                            },
                        };
                    }
                    None => self.skipped_parse += 1,
                }
                if last_ckpt.elapsed().as_secs() >= 20 {
                    self.w.flush_outputs();
                    if last_cache.elapsed().as_secs_f64() >= board_store::DELTA_FLUSH_S {
                        let base_path = board_store::base_path_in(&self.shadow_dir);
                        let delta_path = board_store::delta_path_in(&self.shadow_dir);
                        let pos_value = pos_to_value(&self.pos);
                        match board_store::flush_delta(
                            &mut self.w.state,
                            &pos_value,
                            &base_path,
                            &delta_path,
                            board_store::DELTA_COMPACT_BYTES,
                            false,
                        ) {
                            Ok(st) => println!(
                                "[follow] board delta flushed (mid-poll): {} records ({} tombstones), \
                                 {} bytes (delta={}B, compacted={}) in {:.2}ms",
                                st.records,
                                st.tombstones,
                                st.bytes_appended,
                                st.delta_size,
                                st.compacted,
                                st.total_ms
                            ),
                            Err(e) => {
                                eprintln!("[follow] board delta flush failed (mid-poll): {e}")
                            }
                        }
                        last_cache = Instant::now();
                    }
                    self.write_state();
                    self.append_ckpt();
                    last_ckpt = Instant::now();
                }
            }
        }
        Ok(processed)
    }

    /// Append one tape-slicing checkpoint: the current input
    /// position and the two output tapes' lengths right after a
    /// flush, so tape bytes [0, len) are exactly the rows folded
    /// from input up to pos. No-op unless --ckpt-index was given.
    fn append_ckpt(&self) {
        let Some(path) = &self.ckpt_index else {
            return;
        };
        use std::io::Write;
        let len = |p: PathBuf| std::fs::metadata(p).map(|m| m.len()).unwrap_or(0);
        let all = len(self.shadow_dir.join("bestbook_books.jsonl"));
        let nba = len(self.shadow_dir.join("bestbook_books_nba.jsonl"));
        if let Ok(mut f) = std::fs::OpenOptions::new()
            .create(true)
            .append(true)
            .open(path)
        {
            let _ = writeln!(
                f,
                "{} {} {} {}",
                self.pos.key, self.pos.offset, all, nba
            );
        }
    }

    fn write_state(&self) {
        let pos_path = self.shadow_dir.join("pos.json");
        let tmp = self.shadow_dir.join("pos.json.tmp");
        if std::fs::write(&tmp, pos_to_json(&self.pos)).is_ok() {
            let _ = std::fs::rename(&tmp, &pos_path);
        }
        let mut books_text = String::new();
        value::py_dumps(
            &Value::Object(self.w.state.books.clone()),
            &mut books_text,
        );
        let state = format!(
            "{{\"pos\": {}, \"emitted\": {}, \"emitted_nba\": {}, \
             \"skipped_parse\": {}, \"nonstandard_skips\": {}, \"lines_in_state\": {}, \
             \"books\": {}}}",
            pos_to_json(&self.pos),
            self.w.emitted,
            self.w.emitted_nba,
            self.skipped_parse,
            NONSTANDARD_SKIPS.load(Ordering::Relaxed),
            self.w.state.lines.len(),
            books_text
        );
        let spath = self.shadow_dir.join("state.json");
        let stmp = self.shadow_dir.join("state.json.tmp");
        if std::fs::write(&stmp, state).is_ok() {
            let _ = std::fs::rename(&stmp, &spath);
        }
        // The v2 exchange-freshness sidecar: the heartbeat
        // books map as its own small file, so any consumer can
        // read the exchanges' newest book_ts without parsing
        // follower state. Written whenever the map is non-empty
        // (on a v1-only board it stays absent, which is itself
        // the signal that no v2 heartbeat has been seen).
        if !self.w.state.books.is_empty() {
            let sidecar = format!(
                "{{\"built_utc\": \"{}\", \"books\": {}}}",
                board_cache::iso_utc(std::time::SystemTime::now()),
                books_text
            );
            let cpath = self.shadow_dir.join("bestbook_books_freshness.json");
            let ctmp = self.shadow_dir.join("bestbook_books_freshness.json.tmp");
            if std::fs::write(&ctmp, sidecar).is_ok() {
                let _ = std::fs::rename(&ctmp, &cpath);
            }
        }
    }
}

fn run_follow(
    stream_dir: &str,
    shadow_dir: &str,
    mapping: &str,
    pos_json: Option<String>,
    poll_ms: u64,
    max_polls: u64,
    shard: Option<(u64, u64)>,
    stop_at: Option<String>,
    ckpt_index: Option<String>,
    roll_bytes: u64,
) -> std::io::Result<()> {
    std::fs::create_dir_all(shadow_dir)?;
    let explicit_pos = pos_json.is_some();
    let pos_path = Path::new(shadow_dir).join("pos.json");
    let pos = if pos_path.exists() {
        let s = std::fs::read_to_string(&pos_path)?;
        pos_from_json(&s).expect("shadow pos.json parses")
    } else if let Some(j) = pos_json {
        pos_from_json(&j).expect("--pos-json parses")
    } else {
        // Default: current end of the live tail, empty board.
        // Once the v2 series exists, its tail is the live one.
        let files = tape_files(Path::new(stream_dir)).unwrap_or_default();
        let live2_path = Path::new(stream_dir).join("bestbook_stream2.jsonl");
        if live2_path.exists() {
            let live_size = std::fs::metadata(&live2_path)
                .map(|m| m.len())
                .unwrap_or(0);
            FollowPos {
                key: "LIVE2".to_string(),
                offset: live_size,
                records: 0,
                live_seg: next_v2_seg_key(&files),
            }
        } else {
            let live_size =
                std::fs::metadata(Path::new(stream_dir).join("bestbook_stream.jsonl"))
                    .map(|m| m.len())
                    .unwrap_or(0);
            FollowPos {
                key: "LIVE".to_string(),
                offset: live_size,
                records: 0,
                live_seg: next_seg_key(&files),
            }
        }
    };
    let out_all = Path::new(shadow_dir).join("bestbook_books.jsonl");
    let out_nba = Path::new(shadow_dir).join("bestbook_books_nba.jsonl");
    // Append mode for the shadow tapes: a follower restart resumes
    // its own tape, like the reference appends to its tapes.
    let mut w = Witness::new_append_with_roll(
        mapping,
        out_all.to_str().unwrap(),
        out_nba.to_str().unwrap(),
        roll_bytes,
    )?;
    w.shard = shard;
    let mut fol = Follower {
        stream_dir: PathBuf::from(stream_dir),
        shadow_dir: PathBuf::from(shadow_dir),
        mapping: mapping.to_string(),
        pos,
        w,
        skipped_parse: 0,
        stop_at,
        hit_stop: false,
        ckpt_index: ckpt_index.map(PathBuf::from),
    };
    // Board cache startup order (Build 1, Item 2):
    // 1. New-format base+delta store (`bestbook_board.base` + `.delta`).
    // 2. If absent, legacy JSON cache (`bestbook_state_cache.json`) for
    //    migration; the first checkpoint writes the new format.
    let base_path = board_store::base_path_in(Path::new(shadow_dir));
    let delta_path = board_store::delta_path_in(Path::new(shadow_dir));
    let cache_path = Path::new(shadow_dir).join("bestbook_state_cache.json");
    let keys: Vec<String> = tape_files(Path::new(stream_dir))
        .map(|f| f.into_iter().map(|(k, _, _)| k).collect())
        .unwrap_or_default();
    if base_path.exists() {
        let info = board_store::load_store_strict(&base_path, &delta_path, &keys);
        if info.truncated_delta_bytes > 0 {
            eprintln!(
                "[follow] board delta truncated {} torn tail bytes",
                info.truncated_delta_bytes
            );
        }
        match info.outcome {
            board_cache::LoadOutcome::Loaded(state, pos_value) => {
                let n_lines = state.lines.len();
                fol.w.state = state;
                if explicit_pos {
                    println!(
                        "[follow] board store loaded: {n_lines} lines (+{} delta) \
                         (position kept from --pos-json)",
                        info.replayed_records
                    );
                } else if let Some(p) = pos_from_value(&pos_value) {
                    fol.pos = p;
                    println!(
                        "[follow] board store loaded: {n_lines} lines (+{} delta), \
                         pos={}",
                        info.replayed_records,
                        pos_to_json(&fol.pos)
                    );
                }
            }
            board_cache::LoadOutcome::Ignored(reason) => {
                println!("[follow] board store ignored: {reason}");
            }
        }
    } else if cache_path.exists() {
        match board_cache::load_board_cache(&cache_path, &keys) {
            board_cache::LoadOutcome::Loaded(state, pos_value) => {
                let n_lines = state.lines.len();
                fol.w.state = state;
                if explicit_pos {
                    println!(
                        "[follow] legacy board cache loaded (migrating): {n_lines} lines \
                         (position kept from --pos-json)"
                    );
                } else if let Some(p) = pos_from_value(&pos_value) {
                    fol.pos = p;
                    println!(
                        "[follow] legacy board cache loaded (migrating): {n_lines} lines, \
                         pos={}",
                        pos_to_json(&fol.pos)
                    );
                }
            }
            board_cache::LoadOutcome::Ignored(reason) => {
                println!("[follow] legacy board cache ignored: {reason}");
            }
        }
    }
    // Catch-up sharding: a shard follower keeps only its own
    // lines from the loaded board. Its emissions for those lines
    // are exactly the sequential follower's (see Witness.shard).
    if let Some((k, n)) = shard {
        fol.w
            .state
            .lines
            .retain(|key, _| witness::shard_of_key(key, n) == k);
        println!(
            "[follow] shard {k}/{n}: retained {} lines",
            fol.w.state.lines.len()
        );
    }
    fol.w.state.dirty.clear();
    fol.write_state();
    println!("[follow] start pos={}", pos_to_json(&fol.pos));
    let mut polls = 0u64;
    let mut last_reload = Instant::now();
    let mut last_cache_save: Option<Instant> = None;
    let mut first_pass = true;
    loop {
        let n = fol.poll()?;
        fol.w.flush_outputs();
        fol.write_state();
        fol.append_ckpt();
        if fol.hit_stop {
            // Rendezvous: leave a final compacted base+delta store
            // at the stop boundary so shard caches merge cleanly.
            let pos_value = pos_to_value(&fol.pos);
            match board_store::flush_delta(
                &mut fol.w.state,
                &pos_value,
                &base_path,
                &delta_path,
                board_store::DELTA_COMPACT_BYTES,
                true,
            ) {
                Ok(st) => println!(
                    "[follow] stop-at-key: final board store flushed+compacted: \
                     {} lines, delta={}B in {:.2}ms",
                    fol.w.state.lines.len(),
                    st.delta_size,
                    st.total_ms
                ),
                Err(e) => {
                    eprintln!("[follow] stop-at-key board store save failed: {e}")
                }
            }
            println!(
                "[follow] stop-at-key reached; exiting at pos={}",
                pos_to_json(&fol.pos)
            );
            return Ok(());
        }
        // Build 1 delta-flush cadence: every 30 s (and immediately
        // when no base exists yet on a non-empty board, e.g. right
        // after legacy JSON migration).
        let need_base = !base_path.exists() && !fol.w.state.lines.is_empty();
        let cache_due = need_base
            || (!fol.w.state.dirty.is_empty()
                && last_cache_save
                    .map(|t| t.elapsed().as_secs_f64() >= board_store::DELTA_FLUSH_S)
                    .unwrap_or(true));
        if cache_due {
            let pos_value = pos_to_value(&fol.pos);
            match board_store::flush_delta(
                &mut fol.w.state,
                &pos_value,
                &base_path,
                &delta_path,
                board_store::DELTA_COMPACT_BYTES,
                false,
            ) {
                Ok(st) => {
                    println!(
                        "[follow] board delta flushed: {} records ({} tombstones), \
                         {} bytes (delta={}B, compacted={}) in {:.2}ms",
                        st.records,
                        st.tombstones,
                        st.bytes_appended,
                        st.delta_size,
                        st.compacted,
                        st.total_ms
                    );
                    last_cache_save = Some(Instant::now());
                }
                Err(e) => {
                    eprintln!("[follow] board delta flush failed: {e}");
                }
            }
        }
        polls += 1;
        if n > 0 {
            println!(
                "[follow] poll {polls}: +{n} records, pos={}",
                pos_to_json(&fol.pos)
            );
        }
        // The reference reloads the mapping on its first loop pass
        // and at most hourly after that (refresh_mapping). The
        // shadow never builds a mapping; the live system's own
        // machinery maintains the file it reloads.
        if first_pass || last_reload.elapsed().as_secs() >= 3600 {
            fol.w.reload_mapping(&fol.mapping.clone());
            last_reload = Instant::now();
            first_pass = false;
        }
        if max_polls > 0 && polls >= max_polls {
            println!("[follow] max-polls reached ({max_polls})");
            return Ok(());
        }
        std::thread::sleep(std::time::Duration::from_millis(poll_ms));
    }
}

/// merge-caches --out PATH --stream-dir D -- CACHE...
/// Assemble the board cache at a shard rendezvous: every input
/// cache must sit at the same position and the line sets must
/// be disjoint (they are, by line-id shard). The merged cache
/// is written through the witness's own save path, so the live
/// follower loads it exactly like one of its own saves.
fn run_merge_caches(
    out: &str,
    stream_dir: Option<String>,
    files: &[String],
) -> std::io::Result<()> {
    let keys: Vec<String> = match &stream_dir {
        Some(d) => tape_files(Path::new(d))
            .map(|f| f.into_iter().map(|(k, _, _)| k).collect())
            .unwrap_or_default(),
        None => Vec::new(),
    };
    let dump = |v: &Value| -> String {
        let mut s = String::new();
        value::py_dumps(v, &mut s);
        s
    };
    // load_board_cache does not restore live/seq (they are
    // save-payload bookkeeping), so read them from each input
    // file's header directly: the merged cache should carry the
    // same live/seq a sequential follower would have saved.
    let header_live_seq = |f: &str| -> (Value, Value) {
        use std::io::Read as _;
        let mut buf = vec![0u8; 1 << 16];
        let n = std::fs::File::open(f)
            .and_then(|mut fh| fh.read(&mut buf))
            .unwrap_or(0);
        buf.truncate(n);
        let text = String::from_utf8_lossy(&buf);
        match text.find(", \"lines\": {") {
            Some(idx) => {
                let prefix = format!("{}}}", &text[..idx]);
                match serde_json::from_str::<serde_json::Value>(&prefix) {
                    Ok(sj) => {
                        let v = from_sj(sj);
                        (v.get_or_null("live"), v.get_or_null("seq"))
                    }
                    Err(_) => (Value::Null, Value::Null),
                }
            }
            None => (Value::Null, Value::Null),
        }
    };
    let mut merged: Option<model::BoardState> = None;
    let mut merged_pos: Option<Value> = None;
    let mut merged_live_seq: Option<(Value, Value)> = None;
    for f in files {
        let p = Path::new(f);
        let is_new_store = p.is_dir() || f.ends_with(".base");
        let (state, pos_value, live_seq) = if is_new_store {
            let (bp, dp) = board_store::resolve_store_paths(p);
            let info = board_store::load_store(&bp, &dp, &keys);
            if info.truncated_delta_bytes > 0 {
                eprintln!(
                    "merge-caches: {f}: truncated {} torn delta bytes",
                    info.truncated_delta_bytes
                );
            }
            match info.outcome {
                board_cache::LoadOutcome::Loaded(s, p) => {
                    let ls = (s.live.clone(), s.seq.clone());
                    (s, p, ls)
                }
                board_cache::LoadOutcome::Ignored(reason) => {
                    eprintln!("merge-caches: {f}: store ignored: {reason}");
                    std::process::exit(2);
                }
            }
        } else {
            let (s, p) = match board_cache::load_board_cache(p, &keys) {
                board_cache::LoadOutcome::Loaded(s, p) => (s, p),
                board_cache::LoadOutcome::Ignored(reason) => {
                    eprintln!("merge-caches: {f}: cache ignored: {reason}");
                    std::process::exit(2);
                }
            };
            let ls = header_live_seq(f);
            (s, p, ls)
        };
        match &mut merged {
            None => {
                println!(
                    "merge-caches: {}: {} lines, pos={}",
                    f,
                    state.lines.len(),
                    dump(&pos_value)
                );
                merged = Some(state);
                merged_pos = Some(pos_value);
                merged_live_seq = Some(live_seq);
            }
            Some(m) => {
                let mp = merged_pos.as_ref().unwrap();
                if dump(mp) != dump(&pos_value) {
                    eprintln!(
                        "merge-caches: {f}: position mismatch: {} vs {}",
                        dump(&pos_value),
                        dump(mp)
                    );
                    std::process::exit(2);
                }
                let mls = merged_live_seq.as_ref().unwrap();
                if dump(&mls.0) != dump(&live_seq.0)
                    || dump(&mls.1) != dump(&live_seq.1)
                {
                    eprintln!(
                        "merge-caches: {f}: live/seq header mismatch: {} vs {}",
                        dump(&live_seq.0),
                        dump(&mls.0)
                    );
                    std::process::exit(2);
                }
                // Books are global heartbeat bookkeeping, merged
                // by the same rule BoardState.apply uses.
                for (name, ts) in &state.books {
                    match m.books.iter_mut().find(|(n, _)| n == name) {
                        Some(slot) => slot.1 = ts.clone(),
                        None => m.books.push((name.clone(), ts.clone())),
                    }
                }
                let before = m.lines.len();
                for (k, line) in state.lines {
                    if m.lines.insert(k, line).is_some() {
                        eprintln!(
                            "merge-caches: {f}: line key collision \
                             (shards not disjoint)"
                        );
                        std::process::exit(2);
                    }
                }
                println!(
                    "merge-caches: {}: +{} lines",
                    f,
                    m.lines.len() - before
                );
            }
        }
    }
    let mut merged = merged.expect("merge-caches: no input caches");
    let (live, seq) = merged_live_seq.unwrap();
    merged.live = live;
    merged.seq = seq;
    let pos_value = merged_pos.unwrap();
    if out.ends_with(".json") {
        let st = board_cache::save_board_cache(&merged, &pos_value, Path::new(out))?;
        println!(
            "merge-caches: wrote {} ({} lines, {} bytes)",
            out, st.lines, st.bytes
        );
    } else {
        let (bp, dp) = board_store::resolve_store_paths(Path::new(out));
        let st = board_store::save_base(&merged, &pos_value, &bp)?;
        board_store::truncate_delta(&dp, 0)?;
        println!(
            "merge-caches: wrote {} ({} lines, {} bytes zstd)",
            bp.display(),
            st.lines,
            st.bytes
        );
    }
    Ok(())
}

/// cache-export --dir <shadow_dir> --out <path> [--stream-dir D]
/// Load the new-format base+delta board store and write a legacy JSON
/// cache via save_board_cache (byte-format identical).
fn run_cache_export(
    dir: &str,
    out: &str,
    stream_dir: Option<String>,
) -> std::io::Result<()> {
    let (bp, dp) = board_store::resolve_store_paths(Path::new(dir));
    let keys: Vec<String> = match &stream_dir {
        Some(d) => tape_files(Path::new(d))
            .map(|f| f.into_iter().map(|(k, _, _)| k).collect())
            .unwrap_or_default(),
        None => Vec::new(),
    };
    let info = if stream_dir.is_some() {
        board_store::load_store_strict(&bp, &dp, &keys)
    } else {
        board_store::load_store(&bp, &dp, &[])
    };
    if info.truncated_delta_bytes > 0 {
        eprintln!(
            "cache-export: truncated {} torn delta bytes",
            info.truncated_delta_bytes
        );
    }
    match info.outcome {
        board_cache::LoadOutcome::Loaded(state, pos) => {
            let st = board_cache::save_board_cache(&state, &pos, Path::new(out))?;
            println!(
                "{{\"exported\": true, \"lines\": {}, \"bytes\": {}, \"save_s\": {:.3}, \"replayed_delta\": {}}}",
                st.lines, st.bytes, st.total_s, info.replayed_records
            );
            Ok(())
        }
        board_cache::LoadOutcome::Ignored(reason) => {
            eprintln!("cache-export: store ignored: {reason}");
            std::process::exit(2);
        }
    }
}

/// cache --load PATH [--save PATH] [--stream-dir D]
/// Load a board cache with the witness's own semantics and
/// report timings; with --save, write it back out (fresh-witness
/// state: live/seq at their defaults, the loaded pos) so the
/// round trip can be byte-compared against the original file.
fn run_cache(
    load: &str,
    save: Option<String>,
    stream_dir: Option<String>,
) -> std::io::Result<()> {
    let keys: Vec<String> = match &stream_dir {
        Some(d) => tape_files(Path::new(d))
            .map(|f| f.into_iter().map(|(k, _, _)| k).collect())
            .unwrap_or_default(),
        None => Vec::new(),
    };
    let file_bytes = std::fs::metadata(load).map(|m| m.len()).unwrap_or(0);
    let t0 = Instant::now();
    match board_cache::load_board_cache(Path::new(load), &keys) {
        board_cache::LoadOutcome::Ignored(reason) => {
            println!(
                "{{\"loaded\": false, \"reason\": \"{}\", \"file_bytes\": {}}}",
                reason.replace('"', "'"),
                file_bytes
            );
            Ok(())
        }
        board_cache::LoadOutcome::Loaded(state, pos) => {
            let load_s = t0.elapsed().as_secs_f64();
            let mut out = format!(
                "{{\"loaded\": true, \"lines\": {}, \"file_bytes\": {}, \
                 \"load_s\": {:.3}, \"pos\": {}}}",
                state.lines.len(),
                file_bytes,
                load_s,
                {
                    let mut s = String::new();
                    value::py_dumps(&pos, &mut s);
                    s
                }
            );
            if let Some(save_path) = save {
                let st = board_cache::save_board_cache(
                    &state,
                    &pos,
                    Path::new(&save_path),
                )?;
                out = format!(
                    "{}, \"saved\": {{\"bytes\": {}, \"save_s\": {:.3}}}}}",
                    out.trim_end_matches('}'),
                    st.bytes,
                    st.total_s
                );
            }
            println!("{out}");
            Ok(())
        }
    }
}

fn get_arg(args: &[String], name: &str) -> Option<String> {
    args.windows(2)
        .find(|w| w[0] == name)
        .map(|w| w[1].clone())
}

fn main() -> std::io::Result<()> {
    let args: Vec<String> = std::env::args().collect();
    let mode = args.get(1).map(|s| s.as_str()).unwrap_or("");
    match mode {
        "replay" => {
            let mapping = get_arg(&args, "--mapping").expect("--mapping required");
            let out_all = get_arg(&args, "--out-all").expect("--out-all required");
            let out_nba = get_arg(&args, "--out-nba").expect("--out-nba required");
            let max_records: u64 = get_arg(&args, "--max-records")
                .and_then(|s| s.parse().ok())
                .unwrap_or(0);
            let skip_records: u64 = get_arg(&args, "--skip-records")
                .and_then(|s| s.parse().ok())
                .unwrap_or(0);
            let roll_bytes = resolve_roll_bytes(&args);
            let dashdash = args
                .iter()
                .position(|a| a == "--")
                .expect("replay requires `--` before the file list");
            let files: Vec<String> = args[dashdash + 1..].to_vec();
            run_replay(
                &mapping,
                &out_all,
                &out_nba,
                max_records,
                skip_records,
                roll_bytes,
                &files,
            )
        }
        "cache" => {
            let load = get_arg(&args, "--load").expect("--load required");
            let save = get_arg(&args, "--save");
            let stream_dir = get_arg(&args, "--stream-dir");
            run_cache(&load, save, stream_dir)
        }
        "cache-export" => {
            let dir = get_arg(&args, "--dir").expect("--dir required");
            let out = get_arg(&args, "--out").expect("--out required");
            let stream_dir = get_arg(&args, "--stream-dir");
            run_cache_export(&dir, &out, stream_dir)
        }
        "follow" => {
            let stream_dir =
                get_arg(&args, "--stream-dir").expect("--stream-dir required");
            let shadow_dir =
                get_arg(&args, "--shadow-dir").expect("--shadow-dir required");
            let mapping = get_arg(&args, "--mapping").expect("--mapping required");
            let pos_json = get_arg(&args, "--pos-json");
            let poll_ms: u64 = get_arg(&args, "--poll-ms")
                .and_then(|s| s.parse().ok())
                .unwrap_or(2000);
            let max_polls: u64 = get_arg(&args, "--max-polls")
                .and_then(|s| s.parse().ok())
                .unwrap_or(0);
            let shard = get_arg(&args, "--shard").and_then(|s| {
                let (a, b) = s.split_once('/')?;
                match (a.parse::<u64>(), b.parse::<u64>()) {
                    (Ok(k), Ok(n)) if n > 0 && k < n => Some((k, n)),
                    _ => None,
                }
            });
            let stop_at = get_arg(&args, "--stop-at-key");
            let ckpt_index = get_arg(&args, "--ckpt-index");
            let roll_bytes = resolve_roll_bytes(&args);
            run_follow(
                &stream_dir,
                &shadow_dir,
                &mapping,
                pos_json,
                poll_ms,
                max_polls,
                shard,
                stop_at,
                ckpt_index,
                roll_bytes,
            )
        }
        "merge-caches" => {
            let out = get_arg(&args, "--out").expect("--out required");
            let stream_dir = get_arg(&args, "--stream-dir");
            let dashdash = args
                .iter()
                .position(|a| a == "--")
                .expect("merge-caches requires `--` before the file list");
            let files: Vec<String> = args[dashdash + 1..].to_vec();
            run_merge_caches(&out, stream_dir, &files)
        }
        _ => {
            eprintln!("usage: bestbook-witness-rs <replay|follow|cache|cache-export|merge-caches> [args]");
            std::process::exit(2);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{has_nonstandard_token, next_v2_seg_key, tape_files};

    #[test]
    fn tape_files_orders_v1_series_then_v2_series() {
        let dir = std::env::temp_dir().join(format!(
            "bestbook_witness_dual_series_{}",
            std::process::id()
        ));
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(&dir).unwrap();
        for name in [
            "bestbook_stream_seg010.jsonl",
            "bestbook_stream_seg009.jsonl.gz",
            "bestbook_stream.jsonl",
            "bestbook_stream2_seg000002.jsonl",
            "bestbook_stream2_seg000001.jsonl.gz",
            "bestbook_stream2.jsonl",
            "unrelated.jsonl",
        ] {
            std::fs::write(dir.join(name), b"").unwrap();
        }
        let files = tape_files(&dir).unwrap();
        let keys: Vec<&str> = files.iter().map(|(k, _, _)| k.as_str()).collect();
        assert_eq!(
            keys,
            [
                "bestbook_stream_seg009.jsonl",
                "bestbook_stream_seg010.jsonl",
                "LIVE",
                "bestbook_stream2_seg000001.jsonl",
                "bestbook_stream2_seg000002.jsonl",
                "LIVE2",
            ]
        );
        assert_eq!(
            next_v2_seg_key(&files).as_deref(),
            Some("bestbook_stream2_seg000003.jsonl")
        );
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn nonstandard_token_scanner() {
        assert!(has_nonstandard_token(br#"{"prob": NaN}"#));
        assert!(has_nonstandard_token(br#"{"prob":Infinity,"x":1}"#));
        assert!(has_nonstandard_token(br#"{"prob": -Infinity}"#));
        assert!(has_nonstandard_token(br#"{"a": "x\\" , "b": NaN}"#));
        assert!(!has_nonstandard_token(br#"{"prob": "NaN"}"#));
        assert!(!has_nonstandard_token(br#"{"prob": "a\"NaN"}"#));
        assert!(!has_nonstandard_token(br#"{"prob": NaNfoo}"#));
        assert!(!has_nonstandard_token(br#"{"prob": foo-Infinity}"#));
        assert!(!has_nonstandard_token(br#"{"prob": 1e-5, "ok": true}"#));
        assert!(!has_nonstandard_token(br#"{"prob": "Infinity -Infinity"}"#));
    }
}
