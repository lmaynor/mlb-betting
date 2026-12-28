//! A JSON value type that mirrors CPython's `json` semantics closely
//! enough for byte-identical tape output:
//!
//! - Numbers keep their Python classification: a token without
//!   '.'/'e' is an int (arbitrary precision, printed verbatim except
//!   "-0" -> "0"); anything else is an IEEE-754 double printed with
//!   CPython's `float.__repr__` rules (shortest round-trip digits,
//!   fixed notation for -4 < decpt <= 16 wait: decpt in (-4, 16],
//!   scientific otherwise, "Infinity"/"NaN" spellings).
//! - Object key order is insertion order; duplicate keys collapse
//!   last-wins at first position (serde_json's preserve_order map
//!   already does exactly this, like a Python dict).
//! - String output uses ensure_ascii escaping exactly like
//!   `json.dumps` defaults.

use std::cell::RefCell;
use std::hash::{Hash, Hasher};
use std::rc::Rc;

#[derive(Clone, Debug)]
pub enum Value {
    Null,
    Bool(bool),
    /// Canonical decimal string of a Python int (no leading zeros,
    /// "-0" normalized to "0"). Arbitrary precision preserved.
    Int(String),
    Float(f64),
    /// Reference-counted: field values are cloned constantly on
    /// the hot path (every emitted row carries ~15 of them), and
    /// an Rc bump is far cheaper than a fresh String allocation.
    Str(Rc<str>),
    Array(Vec<Value>),
    Object(Vec<(String, Value)>),
}

impl Value {
    pub fn str_of(s: &str) -> Value {
        Value::Str(Rc::from(s))
    }
}

impl Default for Value {
    fn default() -> Self {
        Value::Null
    }
}

impl Value {
    pub fn is_null(&self) -> bool {
        matches!(self, Value::Null)
    }

    /// Object field lookup; Null for missing keys and non-objects
    /// (mirrors `.get(key)` returning None on the dicts we read).
    pub fn get_or_null(&self, key: &str) -> Value {
        match self {
            Value::Object(pairs) => pairs
                .iter()
                .find(|(k, _)| k == key)
                .map(|(_, v)| v.clone())
                .unwrap_or(Value::Null),
            _ => Value::Null,
        }
    }

    pub fn get_ref(&self, key: &str) -> Option<&Value> {
        match self {
            Value::Object(pairs) => pairs.iter().find(|(k, _)| k == key).map(|(_, v)| v),
            _ => None,
        }
    }

    /// CPython truthiness.
    pub fn py_truthy(&self) -> bool {
        match self {
            Value::Null => false,
            Value::Bool(b) => *b,
            Value::Int(s) => s != "0",
            Value::Float(f) => *f != 0.0,
            Value::Str(s) => !s.is_empty(),
            Value::Array(a) => !a.is_empty(),
            Value::Object(o) => !o.is_empty(),
        }
    }

    /// Python `float(value)` for the scalar shapes that occur in
    /// this feed. None where CPython would raise TypeError /
    /// ValueError (callers treat that as the crash case it is in
    /// the reference implementation).
    pub fn py_float(&self) -> Option<f64> {
        match self {
            Value::Int(s) => s.parse::<f64>().ok(),
            Value::Float(f) => Some(*f),
            Value::Bool(b) => Some(if *b { 1.0 } else { 0.0 }),
            Value::Str(s) => parse_py_float_str(s),
            _ => None,
        }
    }
}

fn parse_py_float_str(s: &str) -> Option<f64> {
    let t = s.trim();
    // CPython float() accepts underscores between digits; Rust does
    // not. Dropping them is slightly more permissive than CPython
    // (it also accepts "1__0" here) — an accepted, documented edge.
    let cleaned: String = t.chars().filter(|c| *c != '_').collect();
    cleaned.parse::<f64>().ok()
}

/// Borrowing variant of from_sj: converts a serde_json value by
/// reference (used on the parse hot path, where only selected
/// fields of a record are materialized).
pub fn from_sj_ref(v: &serde_json::Value) -> Value {
    match v {
        serde_json::Value::Null => Value::Null,
        serde_json::Value::Bool(b) => Value::Bool(*b),
        serde_json::Value::Number(n) => {
            let tok = n.as_str();
            if tok.bytes().any(|c| c == b'.' || c == b'e' || c == b'E') {
                Value::Float(tok.parse::<f64>().unwrap_or(f64::NAN))
            } else if tok == "-0" {
                Value::Int("0".to_string())
            } else {
                Value::Int(tok.to_string())
            }
        }
        serde_json::Value::String(s) => Value::Str(Rc::from(s.as_str())),
        serde_json::Value::Array(a) => {
            Value::Array(a.iter().map(from_sj_ref).collect())
        }
        serde_json::Value::Object(m) => Value::Object(
            m.iter()
                .map(|(k, v)| (k.clone(), from_sj_ref(v)))
                .collect(),
        ),
    }
}

/// Convert a serde_json value (parsed with preserve_order +
/// arbitrary_precision) into our Value, classifying numbers the way
/// CPython's json.loads does.
pub fn from_sj(v: serde_json::Value) -> Value {
    match v {
        serde_json::Value::Null => Value::Null,
        serde_json::Value::Bool(b) => Value::Bool(b),
        serde_json::Value::Number(n) => {
            let tok = n.as_str();
            if tok.bytes().any(|c| c == b'.' || c == b'e' || c == b'E') {
                // serde may respell the exponent ("1e2" -> "1e+2");
                // the parsed double is identical either way.
                Value::Float(tok.parse::<f64>().unwrap_or(f64::NAN))
            } else if tok == "-0" {
                Value::Int("0".to_string())
            } else {
                Value::Int(tok.to_string())
            }
        }
        serde_json::Value::String(s) => Value::Str(Rc::from(s)),
        serde_json::Value::Array(a) => {
            Value::Array(a.into_iter().map(from_sj).collect())
        }
        serde_json::Value::Object(m) => {
            Value::Object(m.into_iter().map(|(k, v)| (k, from_sj(v))).collect())
        }
    }
}

/// Classify a borrowed `serde_json::value::RawValue` token into
/// `Value` using the exact same rules as `from_sj_ref`, without
/// allocating a DOM tree for scalars.
pub fn scalar_from_raw(raw: &serde_json::value::RawValue) -> Value {
    let tok = raw.get();
    let bytes = tok.as_bytes();
    if bytes.is_empty() {
        return Value::Null;
    }
    match bytes[0] {
        b'"' => {
            let inner = &tok[1..tok.len() - 1];
            if !inner.as_bytes().contains(&b'\\') {
                return Value::Str(Rc::from(inner));
            }
            match serde_json::from_str::<crate::raw::CowStr<'_>>(tok) {
                Ok(cs) => Value::Str(Rc::from(cs.0.as_ref())),
                Err(_) => fallback_raw_dom(tok),
            }
        }
        b't' => Value::Bool(true),
        b'f' => Value::Bool(false),
        b'n' => Value::Null,
        b'[' | b'{' => fallback_raw_dom(tok),
        _ => {
            if bytes.iter().any(|&c| c == b'.' || c == b'e' || c == b'E') {
                Value::Float(tok.parse::<f64>().unwrap_or(f64::NAN))
            } else if tok == "-0" {
                Value::Int("0".to_string())
            } else {
                Value::Int(tok.to_string())
            }
        }
    }
}

fn fallback_raw_dom(tok: &str) -> Value {
    match serde_json::from_str::<serde_json::Value>(tok) {
        Ok(v) => from_sj_ref(&v),
        Err(_) => {
            crate::note_nonstandard_skip();
            Value::Null
        }
    }
}

/// CPython `==` over JSON values, including the numeric tower
/// (True == 1 == 1.0) and exact int/float comparison for the
/// magnitudes this feed carries.
pub fn py_eq(a: &Value, b: &Value) -> bool {
    if is_numeric(a) && is_numeric(b) {
        return num_eq(a, b);
    }
    match (a, b) {
        (Value::Null, Value::Null) => true,
        (Value::Str(x), Value::Str(y)) => x == y,
        (Value::Array(x), Value::Array(y)) => {
            x.len() == y.len() && x.iter().zip(y.iter()).all(|(u, v)| py_eq(u, v))
        }
        (Value::Object(x), Value::Object(y)) => {
            if x.len() != y.len() {
                return false;
            }
            x.iter().all(|(k, v)| match b.get_ref(k) {
                Some(w) => py_eq(v, w),
                None => false,
            })
        }
        _ => false,
    }
}

fn is_numeric(v: &Value) -> bool {
    matches!(v, Value::Bool(_) | Value::Int(_) | Value::Float(_))
}

/// A JSON number (or bool) reduced for cross-type comparison.
enum NumRep {
    Int(i128),
    /// Canonical decimal string for ints outside i128 (or next to
    /// one). Compared exactly as decimal integers.
    BigInt(String),
    Float(f64),
}

fn num_rep(v: &Value) -> NumRep {
    match v {
        Value::Bool(b) => NumRep::Int(if *b { 1 } else { 0 }),
        Value::Int(s) => match s.parse::<i128>() {
            Ok(i) => NumRep::Int(i),
            Err(_) => NumRep::BigInt(s.clone()),
        },
        Value::Float(f) => NumRep::Float(*f),
        _ => unreachable!("num_rep on non-numeric"),
    }
}

fn num_eq(a: &Value, b: &Value) -> bool {
    use NumRep::*;
    match (num_rep(a), num_rep(b)) {
        (Int(x), Int(y)) => x == y,
        (BigInt(x), BigInt(y)) => x == y,
        (Float(x), Float(y)) => x == y,
        (Int(x), BigInt(y)) | (BigInt(y), Int(x)) => {
            // x fits i128, y does not -> unequal unless y is x's
            // spelling, which cannot happen (parse would have fit).
            let _ = (x, y);
            false
        }
        (Int(x), Float(f)) | (Float(f), Int(x)) => int_float_eq(x, f),
        (BigInt(s), Float(f)) | (Float(f), BigInt(s)) => {
            // Exact comparison of a >i128 int against a double:
            // the double's magnitude is < 2^1024; parse the decimal
            // string to f64 and compare — exact when the int is
            // representable, which is the only case equality can
            // hold with room to spare at these magnitudes.
            match s.parse::<f64>() {
                Ok(g) => g == f && int_string_is_exact_f64(&s, f),
                Err(_) => false,
            }
        }
    }
}

fn int_string_is_exact_f64(s: &str, f: f64) -> bool {
    // f is the correctly rounded parse of s; equality in the
    // mathematical sense additionally needs s's integer to be
    // exactly representable. Check by formatting f back as an
    // integer when it is integral.
    if f.fract() != 0.0 || !f.is_finite() {
        return false;
    }
    let fi = format!("{:.0}", f);
    fi == s || (s.starts_with('+') && fi == s[1..])
}

fn int_float_eq(x: i128, f: f64) -> bool {
    if f.is_nan() || f.is_infinite() {
        return false;
    }
    // CPython compares int == float exactly. For |x| < 2^127 the
    // float is integral-valued whenever it can equal an int of
    // this size class in our data; do the exact check via i128
    // when f is integral and in range, else fall back to f64
    // comparison (only reachable for huge x where it is exact
    // enough to answer "not equal" correctly in practice).
    if f.fract() == 0.0 && f >= -170141183460469231731687303715884105728.0
        && f <= 170141183460469231731687303715884105727.0
    {
        return f as i128 == x;
    }
    (x as f64) == f
}

/// A hashable dict-key view of a scalar JSON value with CPython
/// dict semantics: True, 1 and 1.0 are the same key; "1" is not.
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum PyKey {
    Null,
    Num(NumKey),
    Str(Rc<str>),
}

#[derive(Clone, Debug)]
pub enum NumKey {
    Int(i128),
    /// Bits of a non-integral (or infinite) double; NaN is
    /// canonicalized to one payload. -0.0 folds to Int(0).
    Float(u64),
}

impl PartialEq for NumKey {
    fn eq(&self, other: &Self) -> bool {
        match (self, other) {
            (NumKey::Int(x), NumKey::Int(y)) => x == y,
            (NumKey::Float(x), NumKey::Float(y)) => x == y,
            _ => false,
        }
    }
}
impl Eq for NumKey {}
impl Hash for NumKey {
    fn hash<H: Hasher>(&self, state: &mut H) {
        match self {
            NumKey::Int(i) => {
                state.write_u8(1);
                state.write_i128(*i);
            }
            NumKey::Float(bits) => {
                state.write_u8(2);
                state.write_u64(*bits);
            }
        }
    }
}

impl PyKey {
    /// Build the dict key for a scalar value. Panics on Array /
    /// Object, where CPython raises TypeError: unhashable — the
    /// same hard failure, surfaced loudly rather than silently.
    pub fn from_value(v: &Value) -> PyKey {
        match v {
            Value::Null => PyKey::Null,
            Value::Bool(b) => PyKey::Num(NumKey::Int(if *b { 1 } else { 0 })),
            Value::Int(s) => match s.parse::<i128>() {
                Ok(i) => PyKey::Num(NumKey::Int(i)),
                Err(_) => match s.parse::<f64>() {
                    Ok(f) => float_key(f),
                    Err(_) => panic!("unparseable int token as dict key: {s}"),
                },
            },
            Value::Float(f) => float_key(*f),
            Value::Str(s) => PyKey::Str(s.clone()), // Rc bump
            Value::Array(_) | Value::Object(_) => {
                panic!("unhashable type used as dict key (CPython TypeError case)")
            }
        }
    }
}

fn float_key(f: f64) -> PyKey {
    if f.is_nan() {
        // CPython dict lookup for NaN keys is identity-based; a
        // NaN book/side/id cannot occur in this feed. Canonicalize.
        return PyKey::Num(NumKey::Float(f64::NAN.to_bits()));
    }
    if f == 0.0 {
        return PyKey::Num(NumKey::Int(0));
    }
    if f.fract() == 0.0 && f.abs() < 1.7e38 {
        return PyKey::Num(NumKey::Int(f as i128));
    }
    PyKey::Num(NumKey::Float(f.to_bits()))
}

impl Hash for PyKey {
    fn hash<H: Hasher>(&self, state: &mut H) {
        match self {
            PyKey::Null => state.write_u8(0),
            PyKey::Num(n) => {
                state.write_u8(1);
                n.hash(state);
            }
            PyKey::Str(s) => {
                state.write_u8(2);
                s.hash(state);
            }
        }
    }
}

/// CPython float repr (what json.dumps emits for a double).
pub fn fmt_f64(f: f64) -> String {
    if f.is_nan() {
        return "NaN".to_string();
    }
    if f.is_infinite() {
        return if f > 0.0 {
            "Infinity".to_string()
        } else {
            "-Infinity".to_string()
        };
    }
    if f == 0.0 {
        return if f.is_sign_negative() {
            "-0.0".to_string()
        } else {
            "0.0".to_string()
        };
    }
    let neg = f < 0.0;
    let a = f.abs();
    // Rust's LowerExp formatting uses the same shortest-round-trip
    // digit generation as Display (Grisu with exact fallback), so
    // the digits match CPython's dtoa mode 0; only the rendering
    // (fixed vs scientific, exponent spelling) differs, and that
    // is CPython's format_float_short 'r' rule applied here.
    let s = format!("{:e}", a);
    let (mant, exp_s) = s.split_once('e').expect("LowerExp always has e");
    let exp: i32 = exp_s.parse().expect("exponent parses");
    let digits: String = mant.chars().filter(|c| *c != '.').collect();
    let decpt = exp + 1; // value = 0.digits * 10^decpt
    let n = digits.len() as i32;
    let mut out = String::new();
    if neg {
        out.push('-');
    }
    if decpt <= -4 || decpt > 16 {
        out.push_str(&digits[..1]);
        if digits.len() > 1 {
            out.push('.');
            out.push_str(&digits[1..]);
        }
        out.push('e');
        let e = decpt - 1;
        out.push(if e >= 0 { '+' } else { '-' });
        let ae = e.abs();
        if ae < 10 {
            out.push('0');
        }
        out.push_str(&ae.to_string());
    } else if decpt <= 0 {
        out.push_str("0.");
        for _ in 0..(-decpt) {
            out.push('0');
        }
        out.push_str(&digits);
    } else if decpt >= n {
        out.push_str(&digits);
        for _ in 0..(decpt - n) {
            out.push('0');
        }
        out.push_str(".0");
    } else {
        let d = decpt as usize;
        out.push_str(&digits[..d]);
        out.push('.');
        out.push_str(&digits[d..]);
    }
    out
}

/// json.dumps string escaping with ensure_ascii=True (the default).
pub fn escape_json_string(s: &str, out: &mut String) {
    out.push('"');
    for c in s.chars() {
        match c {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            '\u{08}' => out.push_str("\\b"),
            '\u{0c}' => out.push_str("\\f"),
            c if (' '..='~').contains(&c) => out.push(c),
            c => {
                let cp = c as u32;
                if cp <= 0xFFFF {
                    out.push_str(&format!("\\u{:04x}", cp));
                } else {
                    let v = cp - 0x10000;
                    let hi = 0xD800 + (v >> 10);
                    let lo = 0xDC00 + (v & 0x3FF);
                    out.push_str(&format!("\\u{:04x}\\u{:04x}", hi, lo));
                }
            }
        }
    }
    out.push('"');
}

/// Serialize exactly like CPython `json.dumps` with default
/// separators (", ", ": ") and ensure_ascii=True.
pub fn py_dumps(v: &Value, out: &mut String) {
    match v {
        Value::Null => out.push_str("null"),
        Value::Bool(true) => out.push_str("true"),
        Value::Bool(false) => out.push_str("false"),
        Value::Int(s) => out.push_str(s),
        Value::Float(f) => out.push_str(&fmt_f64(*f)),
        Value::Str(s) => escape_json_string(s, out),
        Value::Array(items) => {
            out.push('[');
            for (i, it) in items.iter().enumerate() {
                if i > 0 {
                    out.push_str(", ");
                }
                py_dumps(it, out);
            }
            out.push(']');
        }
        Value::Object(pairs) => {
            out.push('{');
            for (i, (k, val)) in pairs.iter().enumerate() {
                if i > 0 {
                    out.push_str(", ");
                }
                escape_json_string(k, out);
                out.push_str(": ");
                py_dumps(val, out);
            }
            out.push('}');
        }
    }
}

/// Fast, non-cryptographic hash builders for every hot-path map
/// in the port. CPython caches string hashes inside the string
/// object, so its dict operations never re-hash; the std
/// SipHash maps would re-hash short strings on every one of the
/// ~100k key operations a big record drives. FxHash is the
/// standard rustc hash: much cheaper per key, and these maps are
/// internal state only (hash values never reach the tape).
pub type FxBuildHasher = std::hash::BuildHasherDefault<rustc_hash::FxHasher>;
pub type FxHashMap<K, V> = std::collections::HashMap<K, V, FxBuildHasher>;
pub type FxHashSet<K> = std::collections::HashSet<K, FxBuildHasher>;
pub type FxIndexMap<K, V> = indexmap::IndexMap<K, V, FxBuildHasher>;

thread_local! {
    /// Process-global per-thread string interner. Never evicts;
    /// the vocabulary is closed (books + sides), so growth is
    /// bounded by the feed's book list.
    static STR_INTERNER: RefCell<FxHashMap<Rc<str>, Rc<str>>> =
        RefCell::new(FxHashMap::default());
}

/// Canonicalize `s` into a shared `Rc<str>` via the thread-local
/// interner. Intended for closed-vocabulary fields (book, side).
pub fn intern_str(s: &str) -> Rc<str> {
    STR_INTERNER.with(|cell| {
        let mut map = cell.borrow_mut();
        if let Some(existing) = map.get(s) {
            return existing.clone();
        }
        let rc: Rc<str> = Rc::from(s);
        map.insert(rc.clone(), rc.clone());
        rc
    })
}

/// Intern `Value::Str` via `intern_str`; pass every other variant
/// through unchanged.
pub fn intern_value_str(v: Value) -> Value {
    match v {
        Value::Str(rc) => Value::Str(intern_str(&rc)),
        other => other,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn float_formats_match_cpython() {
        let cases: &[(f64, &str)] = &[
            (0.29, "0.29"),
            (3.4483, "3.4483"),
            (2.0, "2.0"),
            (1e16, "1e+16"),
            (1e15, "1000000000000000.0"),
            (1e-5, "1e-05"),
            (0.0001, "0.0001"),
            (283.69, "283.69"),
            (1796088630.177744, "1796088630.177744"),
            (-0.0, "-0.0"),
            (1.5e-7, "1.5e-07"),
            (123456789.123456789, "123456789.12345679"),
            (0.1, "0.1"),
            (1.0 / 3.0, "0.3333333333333333"),
            (5e-324, "5e-324"),
            (1.7976931348623157e308, "1.7976931348623157e+308"),
            (100.0, "100.0"),
            (0.5, "0.5"),
            (123.456, "123.456"),
            (1e21, "1e+21"),
            (1e20, "1e+20"),
            (9999999999999998.0, "9999999999999998.0"),
            (0.000123, "0.000123"),
            (42.0, "42.0"),
            (-17.25, "-17.25"),
            (3.141592653589793, "3.141592653589793"),
            (2.5e-10, "2.5e-10"),
            (7.4e-5, "7.4e-05"),
            (6.02e23, "6.02e+23"),
            (1.0, "1.0"),
            (0.0, "0.0"),
            (9007199254740992.0, "9007199254740992.0"),
        ];
        for (v, want) in cases {
            assert_eq!(&fmt_f64(*v), want, "fmt_f64({v})");
        }
    }

    #[test]
    fn string_escapes_match_cpython() {
        let cases: &[(&str, &str)] = &[
            ("café", "\"caf\\u00e9\""),
            ("a\"b\\c", "\"a\\\"b\\\\c\""),
            ("x\ny\t\u{01}\u{7f}", "\"x\\ny\\t\\u0001\\u007f\""),
            ("😀", "\"\\ud83d\\ude00\""),
            ("München", "\"M\\u00fcnchen\""),
            ("\u{2028}sep", "\"\\u2028sep\""),
            ("a/b", "\"a/b\""),
        ];
        for (s, want) in cases {
            let mut out = String::new();
            escape_json_string(s, &mut out);
            assert_eq!(&out, want, "escape({s:?})");
        }
    }

    #[test]
    fn number_classification_matches_cpython() {
        let v = from_sj(
            serde_json::from_str(
                r#"{"a": -0, "b": 1e2, "c": 1.50, "d": 123456789012345678901234567890}"#,
            )
            .unwrap(),
        );
        let mut out = String::new();
        py_dumps(&v, &mut out);
        assert_eq!(
            out,
            "{\"a\": 0, \"b\": 100.0, \"c\": 1.5, \"d\": 123456789012345678901234567890}"
        );
    }

    #[test]
    fn scalar_from_raw_matches_from_sj_ref() {
        let cases = [
            "null",
            "true",
            "false",
            "0",
            "-0",
            "-0.0",
            "42",
            "1e2",
            "1.50",
            "1e999",
            "123456789012345678901234567890",
            r#""plain""#,
            r#""caf\u00e9""#,
            r#""a\"b\\c\n""#,
            r#"[1, "x", {"k": -0}]"#,
            r#"{"nested": [true, 1.5]}"#,
        ];
        for json in cases {
            let raw: Box<serde_json::value::RawValue> = serde_json::from_str(json).unwrap();
            let sj: serde_json::Value = serde_json::from_str(json).unwrap();
            let mut out_raw = String::new();
            let mut out_sj = String::new();
            py_dumps(&scalar_from_raw(&raw), &mut out_raw);
            py_dumps(&from_sj_ref(&sj), &mut out_sj);
            assert_eq!(out_raw, out_sj, "mismatch for {json}");
        }
    }

    #[test]
    fn intern_str_and_value_str() {
        let a1 = intern_str("rank2_test_book_a");
        let a2 = intern_str("rank2_test_book_a");
        assert!(Rc::ptr_eq(&a1, &a2));
        assert_eq!(a1.as_ref(), "rank2_test_book_a");

        let b = intern_str("rank2_test_book_b");
        assert!(!Rc::ptr_eq(&a1, &b));
        assert_eq!(b.as_ref(), "rank2_test_book_b");

        match intern_value_str(Value::str_of("rank2_test_book_a")) {
            Value::Str(rc) => assert!(Rc::ptr_eq(&rc, &a1)),
            other => panic!("expected Value::Str, got {other:?}"),
        }

        // Non-string variants pass through unchanged.
        assert!(matches!(intern_value_str(Value::Null), Value::Null));
        assert!(matches!(intern_value_str(Value::Bool(true)), Value::Bool(true)));
        assert!(matches!(intern_value_str(Value::Int("42".to_string())), Value::Int(ref s) if s == "42"));
        assert!(matches!(intern_value_str(Value::Float(1.5)), Value::Float(f) if f == 1.5));
        assert!(matches!(
            intern_value_str(Value::Array(vec![Value::Int("1".to_string())])),
            Value::Array(ref v) if v.len() == 1
        ));
        assert!(matches!(
            intern_value_str(Value::Object(vec![("k".to_string(), Value::Bool(false))])),
            Value::Object(ref v) if v.len() == 1 && v[0].0 == "k"
        ));
    }
}
