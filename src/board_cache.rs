//! Board-cache load/save, a port of the reference's OPS-140 /
//! OPS-188 machinery (bestbook_query.BoardState.save_cache +
//! bestbook_witness.Witness.load_board_cache /
//! maybe_save_board_cache), folded into this build per the Rust
//! backlog (item 4): the cache is part of the witness, not a
//! separate project.
//!
//! File shape (BoardState.save_cache, unchanged):
//!   {"pos": ..., "live": ..., "seq": ..., "built_utc": iso(),
//!    "lines": {line_id: full line dict, ...}}
//! written with json.dump defaults — the same formatting rules
//! as the tape (", " / ": " separators, ensure_ascii escaping,
//! CPython float repr), so py_dumps is the serializer.
//!
//! Load semantics mirror load_board_cache exactly: any doubt
//! (missing file, age over BOARD_CACHE_MAX_AGE_S, unparseable,
//! lines/pos of the wrong shape, a segment position whose
//! segment rotated away) ignores the cache and the caller falls
//! back to an empty board at its own position. live/seq are NOT
//! restored into the witness's state by load_board_cache (only
//! BoardState.load in the query module restores them); the
//! state's live/seq stay at their defaults until applies update
//! them, exactly as in the witness.

use std::fmt;
use std::io::{BufReader, Write};
use std::path::Path;
use std::rc::Rc;
use std::time::{Instant, SystemTime, UNIX_EPOCH};

use serde::de::{self, DeserializeSeed, Deserializer, IgnoredAny, MapAccess, Visitor};

use crate::model::{BoardState, Line};
use crate::value::{from_sj, py_dumps, PyKey, Value};

/// BOARD_CACHE_MAX_AGE_S in the reference.
pub const BOARD_CACHE_MAX_AGE_S: f64 = 3600.0;
/// BOARD_CACHE_SAVE_S in the reference.
pub const BOARD_CACHE_SAVE_S: f64 = 900.0;

/// datetime.fromtimestamp(ts, timezone.utc).isoformat().
pub fn iso_utc(ts: SystemTime) -> String {
    let dur = ts.duration_since(UNIX_EPOCH).unwrap_or_default();
    let secs = dur.as_secs() as i64;
    let micros = dur.subsec_micros() as i64;
    let (y, m, d, hh, mm, ss) = ymd_hms_utc(secs);
    if micros == 0 {
        format!("{y:04}-{m:02}-{d:02}T{hh:02}:{mm:02}:{ss:02}+00:00")
    } else {
        format!("{y:04}-{m:02}-{d:02}T{hh:02}:{mm:02}:{ss:02}.{micros:06}+00:00")
    }
}

/// Compact UTC stamp used for rotated tape filenames (%Y%m%dT%H%M%SZ).
pub fn roll_stamp_utc(ts: SystemTime) -> String {
    let secs = ts.duration_since(UNIX_EPOCH).unwrap_or_default().as_secs() as i64;
    let (y, m, d, hh, mm, ss) = ymd_hms_utc(secs);
    format!("{y:04}{m:02}{d:02}T{hh:02}{mm:02}{ss:02}Z")
}

fn ymd_hms_utc(secs: i64) -> (i64, i64, i64, i64, i64, i64) {
    let days = secs.div_euclid(86_400);
    let sod = secs.rem_euclid(86_400);
    let (hh, mm, ss) = (sod / 3600, (sod % 3600) / 60, sod % 60);
    // Civil-from-days (Howard Hinnant's algorithm).
    let z = days + 719_468;
    let era = z.div_euclid(146_097);
    let doe = z.rem_euclid(146_097);
    let yoe = (doe - doe / 1460 + doe / 36_524 - doe / 146_096) / 365;
    let mut y = yoe + era * 400;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let d = doy - (153 * mp + 2) / 5 + 1;
    let m = if mp < 10 { mp + 3 } else { mp - 9 };
    if m <= 2 {
        y += 1;
    }
    (y, m, d, hh, mm, ss)
}

/// The cache representation of one board line, appended to
/// `out`: the retained template segments with the current
/// prices' pre-formatted full texts (in list order) spliced in
/// at the original "prices" position. A line whose source
/// object had no "prices" key and still holds no prices is
/// emitted exactly as received; one that gained prices carries
/// the new entry at the end, the shape _apply_price produces
/// on a prices-less line dict.
pub fn line_cache_text(line: &Line, out: &mut String) {
    line.write_cache_text(out);
}

pub struct SaveStats {
    pub total_s: f64,
    pub bytes: usize,
    pub lines: usize,
}

/// Serialize and atomically write the cache (tmp + rename, the
/// reference's os.replace discipline). The payload is STREAMED
/// to the file line by line rather than materialized as a Value
/// tree plus a ~210 MB string: a full board's retained objects
/// are already the memory the witness holds, and a second deep
/// copy for the dump is what OOM-killed the first version of
/// this save on this 6 GB box. (The reference's synchronous
/// dump blocked its consume loop ~31 s per save at ~204 MB
/// before OPS-188 moved it to a daemon thread.)
pub fn save_board_cache(
    state: &BoardState,
    pos: &Value,
    path: &Path,
) -> std::io::Result<SaveStats> {
    let t0 = Instant::now();
    let tmp = path.with_extension("json.tmp");
    let mut bytes = 0usize;
    {
        let f = std::fs::File::create(&tmp)?;
        let mut w = std::io::BufWriter::with_capacity(1 << 20, f);
        let mut emit = |s: &str, w: &mut std::io::BufWriter<std::fs::File>| -> std::io::Result<()> {
            w.write_all(s.as_bytes())?;
            bytes += s.len();
            Ok(())
        };
        let mut scratch = String::new();
        emit("{\"pos\": ", &mut w)?;
        py_dumps(pos, &mut scratch);
        emit(&scratch, &mut w)?;
        scratch.clear();
        emit(", \"live\": ", &mut w)?;
        py_dumps(&state.live, &mut scratch);
        emit(&scratch, &mut w)?;
        scratch.clear();
        emit(", \"seq\": ", &mut w)?;
        py_dumps(&state.seq, &mut scratch);
        emit(&scratch, &mut w)?;
        scratch.clear();
        emit(", \"built_utc\": ", &mut w)?;
        py_dumps(&Value::str_of(&iso_utc(SystemTime::now())), &mut scratch);
        emit(&scratch, &mut w)?;
        scratch.clear();
        emit(", \"lines\": {", &mut w)?;
        let mut first = true;
        for (k, line) in state.lines.iter() {
            if !first {
                emit(", ", &mut w)?;
            }
            first = false;
            let key = match k {
                PyKey::Str(s) => s.to_string(),
                _ => {
                    let mut s = String::new();
                    py_dumps(&line.id, &mut s);
                    s
                }
            };
            crate::value::escape_json_string(&key, &mut scratch);
            scratch.push_str(": ");
            emit(&scratch, &mut w)?;
            scratch.clear();
            line_cache_text(line, &mut scratch);
            emit(&scratch, &mut w)?;
            scratch.clear();
        }
        emit("}}", &mut w)?;
        w.flush()?;
        w.get_ref().sync_all()?;
    }
    std::fs::rename(&tmp, path)?;
    Ok(SaveStats {
        total_s: t0.elapsed().as_secs_f64(),
        bytes,
        lines: state.lines.len(),
    })
}

pub enum LoadOutcome {
    Loaded(BoardState, Value),
    Ignored(String),
}

enum PosState {
    Valid(Value, String),
    Invalid,
}

struct LinesSeed<'a> {
    state: &'a mut BoardState,
    lines_was_map: &'a mut bool,
    abort: &'a mut Option<String>,
}

impl<'de> DeserializeSeed<'de> for LinesSeed<'_> {
    type Value = ();

    fn deserialize<D>(self, deserializer: D) -> Result<Self::Value, D::Error>
    where
        D: Deserializer<'de>,
    {
        deserializer.deserialize_map(LinesVisitor {
            state: self.state,
            lines_was_map: self.lines_was_map,
            abort: self.abort,
        })
    }
}

struct LinesVisitor<'a> {
    state: &'a mut BoardState,
    lines_was_map: &'a mut bool,
    abort: &'a mut Option<String>,
}

impl<'de> Visitor<'de> for LinesVisitor<'_> {
    type Value = ();

    fn expecting(&self, f: &mut fmt::Formatter) -> fmt::Result {
        f.write_str("a lines object")
    }

    fn visit_map<A>(self, mut map: A) -> Result<Self::Value, A::Error>
    where
        A: MapAccess<'de>,
    {
        *self.lines_was_map = true;
        while let Some(key) = map.next_key::<String>()? {
            let v: serde_json::Value = match map.next_value() {
                Ok(v) => v,
                Err(e) => {
                    *self.abort = Some(format!("parse: line {key}: {e}"));
                    return Err(e);
                }
            };
            let line = Line::from_sj(&v);
            self.state
                .lines
                .insert(PyKey::Str(Rc::from(key.as_str())), line);
        }
        Ok(())
    }
}

struct RootVisitor<'a> {
    tape_keys: &'a [String],
    pos: &'a mut Option<PosState>,
    state: &'a mut BoardState,
    saw_lines: &'a mut bool,
    root_was_map: &'a mut bool,
    abort: &'a mut Option<String>,
}

impl<'de> Visitor<'de> for RootVisitor<'_> {
    type Value = ();

    fn expecting(&self, f: &mut fmt::Formatter) -> fmt::Result {
        f.write_str("a board cache root object")
    }

    fn visit_map<A>(self, mut map: A) -> Result<Self::Value, A::Error>
    where
        A: MapAccess<'de>,
    {
        *self.root_was_map = true;
        while let Some(key) = map.next_key::<String>()? {
            match key.as_str() {
                "pos" => {
                    let pos_sj: serde_json::Value = match map.next_value() {
                        Ok(v) => v,
                        Err(e) => {
                            *self.abort = Some("cache missing lines/pos".to_string());
                            return Err(e);
                        }
                    };
                    let pos_state = match pos_sj {
                        serde_json::Value::Object(_) => {
                            let p = from_sj(pos_sj);
                            match p.get_or_null("key") {
                                Value::Str(s) => {
                                    let k = s.to_string();
                                    PosState::Valid(p, k)
                                }
                                _ => PosState::Invalid,
                            }
                        }
                        _ => PosState::Invalid,
                    };
                    *self.pos = Some(pos_state);
                }
                "lines" => {
                    match self.pos {
                        Some(PosState::Valid(_, pos_key))
                            if pos_key != "LIVE"
                                && pos_key != "LIVE2"
                                && !self.tape_keys.iter().any(|k| k == pos_key) =>
                        {
                            *self.abort =
                                Some(format!("cache segment {pos_key} rotated away"));
                            return Err(de::Error::custom("rotated"));
                        }
                        Some(PosState::Invalid) => {
                            *self.abort = Some("cache missing lines/pos".to_string());
                            return Err(de::Error::custom("invalid pos"));
                        }
                        _ => {}
                    }
                    self.state.lines.clear();
                    let mut lines_was_map = false;
                    let seed = LinesSeed {
                        state: self.state,
                        lines_was_map: &mut lines_was_map,
                        abort: self.abort,
                    };
                    if let Err(e) = map.next_value_seed(seed) {
                        if self.abort.is_none() && !lines_was_map {
                            *self.abort =
                                Some("parse: lines is not an object".to_string());
                        }
                        return Err(e);
                    }
                    *self.saw_lines = true;
                }
                _ => {
                    let _: IgnoredAny = map.next_value()?;
                }
            }
        }
        Ok(())
    }
}

/// load_board_cache, with the reference's fallbacks. `tape_keys`
/// is the current segment key list (bestbook_query.tape_files
/// keys) used to prove a non-LIVE cache position's segment still
/// exists. On Loaded, the returned Value is the cache's own pos.
pub fn load_board_cache(path: &Path, tape_keys: &[String]) -> LoadOutcome {
    let meta = match std::fs::metadata(path) {
        Ok(m) => m,
        Err(e) => return LoadOutcome::Ignored(format!("stat: {e}")),
    };
    let age = match meta.modified() {
        Ok(mtime) => SystemTime::now()
            .duration_since(mtime)
            .map(|d| d.as_secs_f64())
            .unwrap_or(0.0),
        Err(_) => 0.0,
    };
    if age > BOARD_CACHE_MAX_AGE_S {
        return LoadOutcome::Ignored(format!("{age:.0}s old"));
    }
    let file = match std::fs::File::open(path) {
        Ok(f) => f,
        Err(e) => return LoadOutcome::Ignored(format!("read: {e}")),
    };
    // Stream the root object entry by entry through a 1 MB
    // BufReader instead of buffering the whole ~210 MB file or
    // building a full serde tree. Each line object is parsed,
    // converted with Line::from_sj, inserted into BoardState,
    // and dropped before the next is read.
    let reader = BufReader::with_capacity(1 << 20, file);
    let mut state = BoardState::default();
    let mut pos: Option<PosState> = None;
    let mut saw_lines = false;
    let mut root_was_map = false;
    let mut abort: Option<String> = None;

    let visitor = RootVisitor {
        tape_keys,
        pos: &mut pos,
        state: &mut state,
        saw_lines: &mut saw_lines,
        root_was_map: &mut root_was_map,
        abort: &mut abort,
    };

    let mut de = serde_json::Deserializer::from_reader(reader);
    if let Err(e) = de.deserialize_map(visitor) {
        if let Some(reason) = abort {
            return LoadOutcome::Ignored(reason);
        }
        if !root_was_map {
            return LoadOutcome::Ignored("parse: root is not an object".to_string());
        }
        return LoadOutcome::Ignored(format!("parse: {e}"));
    }
    if let Err(e) = de.end() {
        return LoadOutcome::Ignored(format!("parse: {e}"));
    }
    if !saw_lines {
        return LoadOutcome::Ignored("cache missing lines/pos".to_string());
    }
    match pos {
        Some(PosState::Valid(pos_val, pos_key)) => {
            if pos_key != "LIVE"
                && pos_key != "LIVE2"
                && !tape_keys.iter().any(|k| k == &pos_key)
            {
                return LoadOutcome::Ignored(format!(
                    "cache segment {pos_key} rotated away"
                ));
            }
            LoadOutcome::Loaded(state, pos_val)
        }
        _ => LoadOutcome::Ignored("cache missing lines/pos".to_string()),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::time::Duration;

    #[test]
    fn iso_matches_python_isoformat() {
        // 2026-12-27T03:38:54.944563+00:00 (the live cache's
        // built_utc at read time) and a whole-second stamp.
        let t = UNIX_EPOCH
            + Duration::from_secs(1_798_342_734)
            + Duration::from_micros(944_563);
        assert_eq!(iso_utc(t), "2026-12-27T03:38:54.944563+00:00");
        let t2 = UNIX_EPOCH + Duration::from_secs(1_798_342_734);
        assert_eq!(iso_utc(t2), "2026-12-27T03:38:54+00:00");
    }

    #[test]
    fn line_cache_text_splices_current_prices() {
        let sj: serde_json::Value = serde_json::from_str(
            r#"{"event": "nba:X", "id": "L1", "prices": [
                {"book": "dk", "side": "yes", "prob": 0.5, "extra": [1, 2]}],
                "outcomes": [{"name": "A"}]}"#,
        )
        .unwrap();
        let line = Line::from_sj(&sj);
        let mut out = String::new();
        line_cache_text(&line, &mut out);
        // Unchanged line: the emitted object is the input,
        // byte for byte in py_dumps formatting.
        assert_eq!(
            out,
            r#"{"event": "nba:X", "id": "L1", "prices": [{"book": "dk", "side": "yes", "prob": 0.5, "extra": [1, 2]}], "outcomes": [{"name": "A"}]}"#
        );
    }

    #[test]
    fn line_cache_text_no_prices_key_stays_plain() {
        let sj: serde_json::Value =
            serde_json::from_str(r#"{"event": "nba:X", "id": "L2"}"#).unwrap();
        let line = Line::from_sj(&sj);
        let mut out = String::new();
        line_cache_text(&line, &mut out);
        assert_eq!(out, r#"{"event": "nba:X", "id": "L2"}"#);
    }

    fn with_temp_cache<F: FnOnce(&Path)>(name: &str, content: &str, f: F) {
        let path = std::env::temp_dir().join(format!(
            "bestbook_witness_r3_{}_{}.json",
            std::process::id(),
            name
        ));
        std::fs::write(&path, content).unwrap();
        f(&path);
        let _ = std::fs::remove_file(&path);
    }

    #[test]
    fn load_board_cache_edge_cases() {
        let keys = vec!["SEG1".to_string()];

        // Valid load (pos before lines)
        with_temp_cache(
            "valid",
            r#"{"pos": {"key": "LIVE", "off": 42}, "live": true, "seq": 9, "lines": {"L1": {"id": "L1"}, "L2": {"id": "L2"}}}"#,
            |p| match load_board_cache(p, &keys) {
                LoadOutcome::Loaded(st, pos) => {
                    assert_eq!(st.lines.len(), 2);
                    match pos.get_or_null("key") {
                        Value::Str(s) => assert_eq!(&*s, "LIVE"),
                        other => panic!("expected Str(LIVE), got {other:?}"),
                    }
                }
                LoadOutcome::Ignored(r) => panic!("expected Loaded, got Ignored({r})"),
            },
        );

        // Foreign key order (lines before pos)
        with_temp_cache(
            "lines_first",
            r#"{"lines": {"L1": {"id": "L1"}}, "extra": [1, {"a": 2}], "pos": {"key": "SEG1"}}"#,
            |p| match load_board_cache(p, &keys) {
                LoadOutcome::Loaded(st, pos) => {
                    assert_eq!(st.lines.len(), 1);
                    match pos.get_or_null("key") {
                        Value::Str(s) => assert_eq!(&*s, "SEG1"),
                        other => panic!("expected Str(SEG1), got {other:?}"),
                    }
                }
                LoadOutcome::Ignored(r) => panic!("expected Loaded, got Ignored({r})"),
            },
        );

        // Rotated pos aborts immediately without parsing lines
        with_temp_cache(
            "rotated_early",
            r#"{"pos": {"key": "OLDSEG"}, "lines": INVALID_JSON"#,
            |p| match load_board_cache(p, &keys) {
                LoadOutcome::Ignored(r) => {
                    assert_eq!(r, "cache segment OLDSEG rotated away");
                }
                LoadOutcome::Loaded(..) => panic!("expected Ignored"),
            },
        );

        // Foreign key order with rotated pos discarded at end
        with_temp_cache(
            "rotated_late",
            r#"{"lines": {"L1": {"id": "L1"}}, "pos": {"key": "OLDSEG"}}"#,
            |p| match load_board_cache(p, &keys) {
                LoadOutcome::Ignored(r) => {
                    assert_eq!(r, "cache segment OLDSEG rotated away");
                }
                LoadOutcome::Loaded(..) => panic!("expected Ignored"),
            },
        );

        // Root not an object
        with_temp_cache("root_arr", r#"[1, 2, 3]"#, |p| match load_board_cache(p, &keys) {
            LoadOutcome::Ignored(r) => assert_eq!(r, "parse: root is not an object"),
            LoadOutcome::Loaded(..) => panic!("expected Ignored"),
        });

        // Lines not an object
        with_temp_cache(
            "lines_not_obj",
            r#"{"pos": {"key": "LIVE"}, "lines": []}"#,
            |p| match load_board_cache(p, &keys) {
                LoadOutcome::Ignored(r) => assert_eq!(r, "parse: lines is not an object"),
                LoadOutcome::Loaded(..) => panic!("expected Ignored"),
            },
        );

        // Missing pos / missing lines
        with_temp_cache("no_pos", r#"{"lines": {}}"#, |p| match load_board_cache(p, &keys) {
            LoadOutcome::Ignored(r) => assert_eq!(r, "cache missing lines/pos"),
            LoadOutcome::Loaded(..) => panic!("expected Ignored"),
        });
        with_temp_cache(
            "no_lines",
            r#"{"pos": {"key": "LIVE"}}"#,
            |p| match load_board_cache(p, &keys) {
                LoadOutcome::Ignored(r) => assert_eq!(r, "cache missing lines/pos"),
                LoadOutcome::Loaded(..) => panic!("expected Ignored"),
            },
        );

        // Invalid pos shape
        with_temp_cache(
            "bad_pos",
            r#"{"pos": {"off": 1}, "lines": {}}"#,
            |p| match load_board_cache(p, &keys) {
                LoadOutcome::Ignored(r) => assert_eq!(r, "cache missing lines/pos"),
                LoadOutcome::Loaded(..) => panic!("expected Ignored"),
            },
        );

        // Bad line value
        with_temp_cache(
            "bad_line",
            r#"{"pos": {"key": "LIVE"}, "lines": {"L9": {bad}}}"#,
            |p| match load_board_cache(p, &keys) {
                LoadOutcome::Ignored(r) => assert!(
                    r.starts_with("parse: line L9: "),
                    "unexpected reason: {r}"
                ),
                LoadOutcome::Loaded(..) => panic!("expected Ignored"),
            },
        );
    }
}
