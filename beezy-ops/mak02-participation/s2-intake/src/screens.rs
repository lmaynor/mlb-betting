use serde_json::Value;

pub const REASON_UNPARSED_AT_INTAKE: &str = "UNPARSED_AT_INTAKE";
pub const REASON_DUPLICATE_AT_INTAKE: &str = "DUPLICATE_AT_INTAKE";
pub const REASON_RFQ_DELETED_EVICTED: &str = "RFQ_DELETED_EVICTED";
pub const REASON_STALE_AT_INTAKE: &str = "STALE_AT_INTAKE";
pub const REASON_NOT_NBA: &str = "S2_ABSTAIN_NOT_NBA";

/// Python truthiness semantics for `serde_json::Value`.
#[inline]
pub fn is_py_truthy(v: &Value) -> bool {
    match v {
        Value::Null => false,
        Value::Bool(b) => *b,
        Value::Number(n) => {
            if let Some(i) = n.as_i64() {
                i != 0
            } else if let Some(u) = n.as_u64() {
                u != 0
            } else if let Some(f) = n.as_f64() {
                f != 0.0
            } else {
                true
            }
        }
        Value::String(s) => !s.is_empty(),
        Value::Array(a) => !a.is_empty(),
        Value::Object(o) => !o.is_empty(),
    }
}

/// Convert a JSON value to string matching Python's `str(v)` for scalar fields used in IDs/tickers.
fn py_str_scalar(v: &Value) -> String {
    match v {
        Value::Null => String::new(),
        Value::String(s) => s.clone(),
        Value::Bool(true) => "True".to_string(),
        Value::Bool(false) => "False".to_string(),
        Value::Number(n) => n.to_string(),
        other => other.to_string(),
    }
}

/// Extract `rfq_id` mirroring `str(msg.get("id") or msg.get("rfq_id") or "").strip()`.
pub fn extract_rfq_id(msg: &Value) -> Option<String> {
    let obj = msg.as_object()?;
    let raw = match obj.get("id") {
        Some(v) if is_py_truthy(v) => v,
        _ => match obj.get("rfq_id") {
            Some(v) if is_py_truthy(v) => v,
            _ => return None,
        },
    };
    let s = py_str_scalar(raw);
    let trimmed = s.trim();
    if trimmed.is_empty() {
        None
    } else {
        Some(trimmed.to_owned())
    }
}

/// Stateless top-of-waterfall screens implementing the exact RUST set from `SCREENS.md`.
///
/// Precedence (matches `runner.py:_classify_rfq_created` and `s2_runner.py:on_rfq_created`):
///   1. `UNPARSED_AT_INTAKE`: `mve_selected_legs` / `legs` (first truthy) must be a JSON array.
///   2. `S2_ABSTAIN_NOT_NBA`: must contain at least one JSON object leg, and every object leg's
///      `event_ticker` must start with `"KXNBA"`.
pub fn screen_rfq_stateless(msg: &Value) -> Result<(), &'static str> {
    let obj = match msg.as_object() {
        Some(o) => o,
        None => return Err(REASON_UNPARSED_AT_INTAKE),
    };

    let raw_legs = match obj.get("mve_selected_legs") {
        Some(v) if is_py_truthy(v) => Some(v),
        _ => match obj.get("legs") {
            Some(v) if is_py_truthy(v) => Some(v),
            _ => None,
        },
    };

    let arr = match raw_legs {
        None => return Err(REASON_NOT_NBA), // Python: `[]` -> has_leg is False -> non_nba
        Some(Value::Array(a)) => a,
        Some(_) => return Err(REASON_UNPARSED_AT_INTAKE),
    };

    let mut has_leg = false;
    for item in arr {
        let Some(leg_obj) = item.as_object() else {
            continue;
        };
        has_leg = true;
        let event_ticker = match leg_obj.get("event_ticker") {
            Some(Value::String(s)) => s.as_str(),
            Some(Value::Null) | None => "",
            Some(_) => return Err(REASON_NOT_NBA),
        };
        if !event_ticker.starts_with("KXNBA") {
            return Err(REASON_NOT_NBA);
        }
    }

    if has_leg {
        Ok(())
    } else {
        Err(REASON_NOT_NBA)
    }
}
