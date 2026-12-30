use std::time::{SystemTime, UNIX_EPOCH};

use chrono::{DateTime, NaiveDate, NaiveDateTime};
use serde_json::Value;

/// Monotonic raw nanoseconds matching Python's `time.clock_gettime(time.CLOCK_MONOTONIC_RAW)`.
#[inline]
pub fn mono_raw_ns() -> u64 {
    let mut ts = libc::timespec {
        tv_sec: 0,
        tv_nsec: 0,
    };
    let rc = unsafe { libc::clock_gettime(libc::CLOCK_MONOTONIC_RAW, &mut ts) };
    if rc != 0 {
        // Fallback should never happen on Linux kernels supporting CLOCK_MONOTONIC_RAW.
        return 0;
    }
    (ts.tv_sec as u64)
        .saturating_mul(1_000_000_000)
        .saturating_add(ts.tv_nsec as u64)
}

/// System wall-clock timestamp in epoch seconds (f64).
#[inline]
pub fn wall_ts() -> f64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_secs_f64())
        .unwrap_or(0.0)
}

/// Parse venue creation timestamp mirroring `admission.parse_venue_created_ts`:
/// checks `msg["created_ts"]` first, then `msg["created_time"]`. Accepts finite
/// numeric epoch seconds (excluding bool) or ISO-8601 strings (`Z` or offset;
/// naive treated as UTC). Returns `None` on missing, unparseable, or non-object input.
pub fn parse_venue_created_ts(msg: &Value) -> Option<f64> {
    let obj = msg.as_object()?;
    let raw = match obj.get("created_ts") {
        Some(v) if !v.is_null() => v,
        _ => obj.get("created_time")?,
    };
    match raw {
        Value::Null | Value::Bool(_) => None,
        Value::Number(n) => {
            let v = n.as_f64()?;
            if v.is_finite() {
                Some(v)
            } else {
                None
            }
        }
        Value::String(s) => parse_iso8601_utc(s),
        _ => None,
    }
}

fn parse_iso8601_utc(raw: &str) -> Option<f64> {
    let trimmed = raw.trim();
    if trimmed.is_empty() {
        return None;
    }
    let normalized = if let Some(prefix) = trimmed.strip_suffix('Z') {
        format!("{prefix}+00:00")
    } else {
        trimmed.to_string()
    };

    // Aware ISO-8601 (RFC 3339, including space separator or +HH:MM / +HHMM offsets).
    if let Ok(dt) = DateTime::parse_from_rfc3339(&normalized) {
        let secs = dt.timestamp() as f64 + (dt.timestamp_subsec_nanos() as f64) * 1e-9;
        return secs.is_finite().then_some(secs);
    }
    for fmt in &[
        "%Y-%m-%d %H:%M:%S%.f%:z",
        "%Y-%m-%dT%H:%M:%S%.f%#z",
        "%Y-%m-%d %H:%M:%S%.f%#z",
    ] {
        if let Ok(dt) = DateTime::parse_from_str(&normalized, fmt) {
            let secs = dt.timestamp() as f64 + (dt.timestamp_subsec_nanos() as f64) * 1e-9;
            return secs.is_finite().then_some(secs);
        }
    }

    // Naive ISO-8601 treated as UTC (matches Python `datetime.fromisoformat`).
    for fmt in &[
        "%Y-%m-%dT%H:%M:%S%.f",
        "%Y-%m-%d %H:%M:%S%.f",
        "%Y-%m-%dT%H:%M",
        "%Y-%m-%d %H:%M",
    ] {
        if let Ok(ndt) = NaiveDateTime::parse_from_str(&normalized, fmt) {
            let dt = ndt.and_utc();
            let secs = dt.timestamp() as f64 + (dt.timestamp_subsec_nanos() as f64) * 1e-9;
            return secs.is_finite().then_some(secs);
        }
    }
    if let Ok(nd) = NaiveDate::parse_from_str(&normalized, "%Y-%m-%d") {
        if let Some(ndt) = nd.and_hms_opt(0, 0, 0) {
            let dt = ndt.and_utc();
            let secs = dt.timestamp() as f64;
            return secs.is_finite().then_some(secs);
        }
    }
    None
}
