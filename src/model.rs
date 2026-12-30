//! Board state: a faithful port of bestbook_query.BoardState and
//! the message/record shapes the witness consumes.
//!
//! Only the fields the witness actually reads are extracted from
//! price and line objects (book, side, american, decimal, prob,
//! fee, size, book_ts, since, line for prices; id, event, type,
//! period, team, player, line, prices for lines). No other field
//! of a price or line object is observable in the emitted tape —
//! verified by reading every `.get(...)` in bestbook_witness.py
//! and BoardState in bestbook_query.py.

use std::borrow::Cow;
use std::cell::RefCell;
use std::rc::Rc;

use serde_json::value::RawValue;

use crate::raw::{RawLine, RawMsg, RawPrice, RawPriceMap, RawRecord};
use crate::value::{
    escape_json_string, from_sj_ref, intern_value_str, py_dumps, py_eq, scalar_from_raw,
    FxHashSet, FxIndexMap, PyKey, Value,
};

type SjMap = serde_json::Map<String, serde_json::Value>;

fn sj_field(m: &SjMap, key: &str) -> Value {
    match m.get(key) {
        Some(v) => from_sj_ref(v),
        None => Value::Null,
    }
}

/// Canonical 10-key order observed on every standard price object
/// in the feed and board cache (alphabetical).
const CANONICAL_PRICE_KEYS: [&str; 10] = [
    "american", "book", "book_ts", "decimal", "fee", "line", "prob", "side", "since", "size",
];

const PRICE_KEY_PAIRS: [&str; 10] = [
    "\"american\": ",
    "\"book\": ",
    "\"book_ts\": ",
    "\"decimal\": ",
    "\"fee\": ",
    "\"line\": ",
    "\"prob\": ",
    "\"side\": ",
    "\"since\": ",
    "\"size\": ",
];

fn price_key_index(k: &str) -> Option<u8> {
    match k {
        "american" => Some(0),
        "book" => Some(1),
        "book_ts" => Some(2),
        "decimal" => Some(3),
        "fee" => Some(4),
        "line" => Some(5),
        "prob" => Some(6),
        "side" => Some(7),
        "since" => Some(8),
        "size" => Some(9),
        _ => None,
    }
}

/// Collapse duplicate keys in a raw pair list with Python dict
/// semantics: a repeated key replaces the earlier pair's value at
/// its first position. Returns `None` when no duplicates exist so
/// the common case allocates nothing.
fn collapse_raw_pairs<'a, 'b>(
    pairs: &'b [(Cow<'a, str>, &'a RawValue)],
) -> Option<Vec<(Cow<'a, str>, &'a RawValue)>> {
    if pairs.len() <= 1 {
        return None;
    }
    let mut dup_at = None;
    for i in 1..pairs.len() {
        let key = pairs[i].0.as_ref();
        if pairs[..i].iter().any(|(k, _)| k.as_ref() == key) {
            dup_at = Some(i);
            break;
        }
    }
    let first_dup = dup_at?;
    let mut out = Vec::with_capacity(pairs.len());
    for (k, v) in &pairs[..first_dup] {
        out.push((k.clone(), *v));
    }
    for (k, v) in &pairs[first_dup..] {
        if let Some(slot) = out.iter_mut().find(|(ek, _)| ek.as_ref() == k.as_ref()) {
            slot.1 = *v;
        } else {
            out.push((k.clone(), *v));
        }
    }
    Some(out)
}

#[derive(Debug)]
struct CustomPrice {
    pairs: Vec<(Rc<str>, Value)>,
    text: RefCell<Option<Rc<str>>>,
}

/// Cache serialization representation for a `Price`.
/// Canonical prices hold only the 10 typed fields (no pair list)
/// and format lazily on first save; any subset, permutation,
/// explicit-null mismatch, or extra key uses `Custom` with the
/// full collapsed pair list and its own lazy text cell.
#[derive(Debug)]
enum PriceRepr {
    Canonical(RefCell<Option<Rc<str>>>),
    Custom(Box<CustomPrice>),
}

/// One held/quoted price. Fields mirror the .get() reads in the
/// reference; missing keys read as Null, exactly like dict.get.
#[derive(Debug)]
pub struct Price {
    pub book: Value,
    pub side: Value,
    pub american: Value,
    pub decimal: Value,
    pub prob: Value,
    pub fee: Value,
    pub size: Value,
    pub book_ts: Value,
    pub since: Value,
    /// The price's "line" field (owning line id).
    pub line_ref: Value,
    /// Board-cache representation (lazy, memoized `py_dumps` text).
    repr: PriceRepr,
}

/// CPython `round()` on a float: round-half-even, returned as
/// an integer. Used only by the v2 american derivation below.
fn py_round_half_even(x: f64) -> i64 {
    let f = x.floor();
    let d = x - f;
    let r = if d > 0.5 {
        f + 1.0
    } else if d < 0.5 {
        f
    } else if (f as i64) % 2 == 0 {
        f
    } else {
        f + 1.0
    };
    r as i64
}

/// American odds derived from a probability, the standard
/// conversion BestBook's own v1 values follow (verified against
/// 812,945 v1 exchange prices on 2026-12-28: exact on 99.35%,
/// off by one on the rest, never more, because BestBook computes
/// from a fuller-precision prob than the 4-decimal wire value).
fn american_from_prob(p: f64) -> i64 {
    if p >= 0.5 {
        py_round_half_even(-(100.0 * p / (1.0 - p)))
    } else {
        py_round_half_even(100.0 * (1.0 - p) / p)
    }
}

impl Price {
    /// Shared constructor fed by already-collapsed `(key, Value)`
    /// pairs in source order (used by both `from_raw` and
    /// `from_sj`).
    ///
    /// v2 handling (OPS-235, Option B): a price with NO "line"
    /// key at all is v2-shaped. That test cannot misfire on v1:
    /// every v1 price carries the key (verified on 1,168,990
    /// prices sampled from the production v1 stream on
    /// 2026-12-28: zero missing). For a v2-shaped price,
    /// `inject_line` (the owning line id, taken from the prices
    /// object's key or the enclosing line) supplies `line_ref`
    /// when the pairs carry none, and the two fields v2 drops
    /// are derived from `prob` exactly as the vendor's migration
    /// guide prescribes and as the normalized tape's consumers
    /// require (they do arithmetic on both): `decimal` = 1/prob,
    /// `american` = the standard conversion. Derived values live
    /// only in the typed fields, never in the cache pair list, so
    /// the board cache keeps the wire shape and derivation
    /// re-applies identically on cache load.
    fn from_collapsed_kv<'a>(
        len: usize,
        iter: impl Iterator<Item = (&'a str, Value)>,
        inject_line: Option<Value>,
    ) -> Rc<Price> {
        let mut american = Value::Null;
        let mut book = Value::Null;
        let mut book_ts = Value::Null;
        let mut decimal = Value::Null;
        let mut fee = Value::Null;
        let mut line_ref = Value::Null;
        let mut prob = Value::Null;
        let mut side = Value::Null;
        let mut since = Value::Null;
        let mut size = Value::Null;

        let mut is_canonical = len == 10;
        let mut custom_pairs: Option<Vec<(Rc<str>, Value)>> = None;
        let mut saw_line_key = false;

        for (i, (k, val)) in iter.enumerate() {
            if let Some(idx) = price_key_index(k) {
                if idx == 5 {
                    saw_line_key = true;
                }
                if is_canonical && i == idx as usize {
                    match idx {
                        0 => american = val,
                        1 => book = val,
                        2 => book_ts = val,
                        3 => decimal = val,
                        4 => fee = val,
                        5 => line_ref = val,
                        6 => prob = val,
                        7 => side = val,
                        8 => since = val,
                        9 => size = val,
                        _ => unreachable!(),
                    }
                    continue;
                }
                if custom_pairs.is_none() {
                    let mut v = Vec::with_capacity(len);
                    if is_canonical {
                        for j in 0..i {
                            let fv = match j {
                                0 => &american,
                                1 => &book,
                                2 => &book_ts,
                                3 => &decimal,
                                4 => &fee,
                                5 => &line_ref,
                                6 => &prob,
                                7 => &side,
                                8 => &since,
                                9 => &size,
                                _ => unreachable!(),
                            };
                            v.push((Rc::from(CANONICAL_PRICE_KEYS[j]), fv.clone()));
                        }
                    }
                    custom_pairs = Some(v);
                }
                is_canonical = false;
                custom_pairs
                    .as_mut()
                    .unwrap()
                    .push((Rc::from(k), val.clone()));
                match idx {
                    0 => american = val,
                    1 => book = val,
                    2 => book_ts = val,
                    3 => decimal = val,
                    4 => fee = val,
                    5 => line_ref = val,
                    6 => prob = val,
                    7 => side = val,
                    8 => since = val,
                    9 => size = val,
                    _ => unreachable!(),
                }
            } else {
                if custom_pairs.is_none() {
                    let mut v = Vec::with_capacity(len);
                    if is_canonical {
                        for j in 0..i {
                            let fv = match j {
                                0 => &american,
                                1 => &book,
                                2 => &book_ts,
                                3 => &decimal,
                                4 => &fee,
                                5 => &line_ref,
                                6 => &prob,
                                7 => &side,
                                8 => &since,
                                9 => &size,
                                _ => unreachable!(),
                            };
                            v.push((Rc::from(CANONICAL_PRICE_KEYS[j]), fv.clone()));
                        }
                    }
                    custom_pairs = Some(v);
                }
                is_canonical = false;
                custom_pairs.as_mut().unwrap().push((Rc::from(k), val));
            }
        }

        if !saw_line_key {
            // v2-shaped price: no "line" key anywhere in the
            // pairs. Supply the owning line from the container
            // and derive the two dropped fields from prob (see
            // the constructor doc). Typed fields only; the cache
            // pair list above keeps the wire shape.
            if line_ref.is_null() {
                if let Some(inj) = inject_line {
                    line_ref = inj;
                }
            }
            if decimal.is_null() {
                if let Some(p) = prob.py_float() {
                    if p > 0.0 {
                        decimal = Value::Float(1.0 / p);
                    }
                }
            }
            if american.is_null() {
                if let Some(p) = prob.py_float() {
                    if p > 0.0 && p < 1.0 {
                        american = Value::Int(american_from_prob(p).to_string());
                    }
                }
            }
        }

        let repr = if is_canonical {
            PriceRepr::Canonical(RefCell::new(None))
        } else {
            PriceRepr::Custom(Box::new(CustomPrice {
                pairs: custom_pairs.unwrap_or_default(),
                text: RefCell::new(None),
            }))
        };

        Rc::new(Price {
            book: intern_value_str(book),
            side: intern_value_str(side),
            american,
            decimal,
            prob,
            fee,
            size,
            book_ts,
            since,
            line_ref,
            repr,
        })
    }

    pub fn from_raw(pairs: &[(Cow<'_, str>, &RawValue)]) -> Rc<Price> {
        // Fast path: 10 keys in exact canonical order (cannot have duplicates).
        if pairs.len() == 10
            && pairs
                .iter()
                .enumerate()
                .all(|(i, (k, _))| k.as_ref() == CANONICAL_PRICE_KEYS[i])
        {
            return Rc::new(Price {
                american: scalar_from_raw(pairs[0].1),
                book: intern_value_str(scalar_from_raw(pairs[1].1)),
                book_ts: scalar_from_raw(pairs[2].1),
                decimal: scalar_from_raw(pairs[3].1),
                fee: scalar_from_raw(pairs[4].1),
                line_ref: scalar_from_raw(pairs[5].1),
                prob: scalar_from_raw(pairs[6].1),
                side: intern_value_str(scalar_from_raw(pairs[7].1)),
                since: scalar_from_raw(pairs[8].1),
                size: scalar_from_raw(pairs[9].1),
                repr: PriceRepr::Canonical(RefCell::new(None)),
            });
        }
        match collapse_raw_pairs(pairs) {
            None => Self::from_collapsed_kv(
                pairs.len(),
                pairs.iter().map(|(k, v)| (k.as_ref(), scalar_from_raw(v))),
                None,
            ),
            Some(collapsed) => Self::from_collapsed_kv(
                collapsed.len(),
                collapsed
                    .iter()
                    .map(|(k, v)| (k.as_ref(), scalar_from_raw(v))),
                None,
            ),
        }
    }

    /// `from_raw` with an owning-line id to inject for a
    /// v2-shaped price (one carrying no "line" key of its own).
    /// The canonical fast path cannot apply: it requires the
    /// "line" key, whose presence makes injection a no-op.
    pub fn from_raw_inject(
        pairs: &[(Cow<'_, str>, &RawValue)],
        inject_line: Option<Value>,
    ) -> Rc<Price> {
        match collapse_raw_pairs(pairs) {
            None => Self::from_collapsed_kv(
                pairs.len(),
                pairs.iter().map(|(k, v)| (k.as_ref(), scalar_from_raw(v))),
                inject_line,
            ),
            Some(collapsed) => Self::from_collapsed_kv(
                collapsed.len(),
                collapsed
                    .iter()
                    .map(|(k, v)| (k.as_ref(), scalar_from_raw(v))),
                inject_line,
            ),
        }
    }

    pub fn from_sj(v: &serde_json::Value) -> Rc<Price> {
        Self::from_sj_inject(v, None)
    }

    /// `from_sj` with an owning-line id to inject for a
    /// v2-shaped price (board-cache lines' embedded prices).
    pub fn from_sj_inject(v: &serde_json::Value, inject_line: Option<Value>) -> Rc<Price> {
        match v {
            serde_json::Value::Object(m) => Self::from_collapsed_kv(
                m.len(),
                m.iter().map(|(k, val)| (k.as_str(), from_sj_ref(val))),
                inject_line,
            ),
            // CPython would raise AttributeError on p.get for a
            // non-dict price and the record would die mid-process.
            // Surface the same hard failure loudly.
            _ => panic!("non-object price in stream record (CPython AttributeError case)"),
        }
    }

    fn field_by_idx(&self, idx: u8) -> &Value {
        match idx {
            0 => &self.american,
            1 => &self.book,
            2 => &self.book_ts,
            3 => &self.decimal,
            4 => &self.fee,
            5 => &self.line_ref,
            6 => &self.prob,
            7 => &self.side,
            8 => &self.since,
            9 => &self.size,
            _ => unreachable!(),
        }
    }

    fn format_ordered(&self, order: &[u8], out: &mut String) {
        out.push('{');
        for (i, &idx) in order.iter().enumerate() {
            if i > 0 {
                out.push_str(", ");
            }
            out.push_str(PRICE_KEY_PAIRS[idx as usize]);
            py_dumps(self.field_by_idx(idx), out);
        }
        out.push('}');
    }

    /// Append this price's exact `py_dumps` text to `out`,
    /// formatting lazily on first use and memoizing the result.
    pub fn write_cache_text(&self, out: &mut String) {
        match &self.repr {
            PriceRepr::Canonical(cell) => {
                let mut slot = cell.borrow_mut();
                if let Some(rc) = slot.as_ref() {
                    out.push_str(rc);
                } else {
                    let mut s = String::with_capacity(200);
                    self.format_ordered(&[0, 1, 2, 3, 4, 5, 6, 7, 8, 9], &mut s);
                    out.push_str(&s);
                    *slot = Some(Rc::from(s));
                }
            }
            PriceRepr::Custom(c) => {
                let mut slot = c.text.borrow_mut();
                if let Some(rc) = slot.as_ref() {
                    out.push_str(rc);
                } else {
                    let mut s = String::with_capacity(c.pairs.len() * 24 + 2);
                    s.push('{');
                    for (i, (k, val)) in c.pairs.iter().enumerate() {
                        if i > 0 {
                            s.push_str(", ");
                        }
                        escape_json_string(k, &mut s);
                        s.push_str(": ");
                        py_dumps(val, &mut s);
                    }
                    s.push('}');
                    out.push_str(&s);
                    *slot = Some(Rc::from(s));
                }
            }
        }
    }

    #[cfg(test)]
    pub fn is_cache_memoized(&self) -> bool {
        match &self.repr {
            PriceRepr::Canonical(cell) => cell.borrow().is_some(),
            PriceRepr::Custom(c) => c.text.borrow().is_some(),
        }
    }

    #[cfg(test)]
    pub fn cache_text_ptr(&self) -> Option<*const str> {
        match &self.repr {
            PriceRepr::Canonical(cell) => cell.borrow().as_ref().map(Rc::as_ptr),
            PriceRepr::Custom(c) => c.text.borrow().as_ref().map(Rc::as_ptr),
        }
    }

    pub fn key(&self) -> (PyKey, PyKey) {
        (PyKey::from_value(&self.book), PyKey::from_value(&self.side))
    }
}

/// price_identity(p) == (american, decimal, prob, fee) under
/// CPython tuple equality.
pub fn price_identity_eq(a: &Price, b: &Price) -> bool {
    py_eq(&a.american, &b.american)
        && py_eq(&a.decimal, &b.decimal)
        && py_eq(&a.prob, &b.prob)
        && py_eq(&a.fee, &b.fee)
}

/// Per-line price index state, mirroring BoardState._pidx /
/// _pidx_bad: Built mirrors the line's prices list exactly (keys
/// in list order); Bad marks a legacy-only line (its prices list
/// holds duplicate (book, side) keys, or an index/list desync was
/// detected) which always takes the original list-filter paths.
#[derive(Debug)]
pub enum IdxState {
    Unbuilt,
    Built(FxIndexMap<(PyKey, PyKey), Rc<Price>>),
    Bad,
}

/// Original key descriptor for a line object, used to build the
/// line's board-cache template lazily on first save.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum LineKey {
    Id,
    Event,
    Type,
    Period,
    Team,
    Player,
    Line,
    Prices,
    /// Index into `LineCache::Deferred::extra`.
    Extra(u32),
}

#[derive(Debug)]
struct LineTemplates {
    pre: Rc<str>,
    post: Rc<str>,
    /// Only populated when `!had_prices`: when the source object
    /// contained a "prices" key, `plain` is never emitted.
    plain: Option<Rc<str>>,
    had_prices: bool,
}

#[derive(Debug)]
enum LineCache {
    /// Deferred line template: retains key order and only the
    /// non-prices fields not already stored on `Line` (typically
    /// just `outcomes`). Avoids both re-converting `prices` and
    /// eagerly running `py_dumps` at apply time.
    Deferred {
        keys: Vec<LineKey>,
        extra: Vec<(String, Value)>,
    },
    /// Memoized formatted segments, built on first cache save.
    Ready(LineTemplates),
}

/// A board line: the fields the witness reads, its held prices
/// list, and its price index. Object identity (Rc) mirrors the
/// Python dict object's identity, which emit_price tests with
/// `is` for its is_one_sided fast path.
#[derive(Debug)]
pub struct Line {
    pub id: Value,
    pub event: Value,
    pub typ: Value,
    pub period: Value,
    pub team: Value,
    pub player: Value,
    /// The line's "line" field (the strike).
    pub strike: Value,
    /// Key count of the source object (CPython dict truthiness of
    /// the line, used by the _process old-side snapshot's `if
    /// line:` check).
    pub key_count: usize,
    pub prices: RefCell<Vec<Rc<Price>>>,
    pub idx: RefCell<IdxState>,
    /// Board-cache template state (backlog item 4): deferred
    /// until the first cache save requests it, then memoized as
    /// pre-formatted `py_dumps` segments split around `"prices"`.
    cache: RefCell<LineCache>,
}

/// One `"key": value` fragment of a py_dumps object.
fn dump_pair(k: &str, v: &Value, out: &mut String) {
    escape_json_string(k, out);
    out.push_str(": ");
    py_dumps(v, out);
}

fn dump_line_key(
    line: &Line,
    key: LineKey,
    extra: &[(String, Value)],
    out: &mut String,
) {
    match key {
        LineKey::Id => {
            out.push_str("\"id\": ");
            py_dumps(&line.id, out);
        }
        LineKey::Event => {
            out.push_str("\"event\": ");
            py_dumps(&line.event, out);
        }
        LineKey::Type => {
            out.push_str("\"type\": ");
            py_dumps(&line.typ, out);
        }
        LineKey::Period => {
            out.push_str("\"period\": ");
            py_dumps(&line.period, out);
        }
        LineKey::Team => {
            out.push_str("\"team\": ");
            py_dumps(&line.team, out);
        }
        LineKey::Player => {
            out.push_str("\"player\": ");
            py_dumps(&line.player, out);
        }
        LineKey::Line => {
            out.push_str("\"line\": ");
            py_dumps(&line.strike, out);
        }
        LineKey::Prices => unreachable!("prices is the splice point"),
        LineKey::Extra(i) => {
            let (k, v) = &extra[i as usize];
            dump_pair(k, v, out);
        }
    }
}

/// Build a line's memoized cache-template segments from its
/// retained fields and key order.
fn build_line_templates(
    line: &Line,
    keys: &[LineKey],
    extra: &[(String, Value)],
) -> LineTemplates {
    let prices_idx = keys.iter().position(|k| *k == LineKey::Prices);
    match prices_idx {
        Some(idx) => {
            let mut pre = String::from("{");
            for (i, &k) in keys[..idx].iter().enumerate() {
                if i > 0 {
                    pre.push_str(", ");
                }
                dump_line_key(line, k, extra, &mut pre);
            }
            if idx > 0 {
                pre.push_str(", ");
            }
            pre.push_str("\"prices\": ");
            let mut post = String::new();
            for &k in &keys[idx + 1..] {
                post.push_str(", ");
                dump_line_key(line, k, extra, &mut post);
            }
            post.push('}');
            LineTemplates {
                pre: Rc::from(pre),
                post: Rc::from(post),
                plain: None,
                had_prices: true,
            }
        }
        None => {
            let mut plain = String::from("{");
            for (i, &k) in keys.iter().enumerate() {
                if i > 0 {
                    plain.push_str(", ");
                }
                dump_line_key(line, k, extra, &mut plain);
            }
            let mut pre = plain.clone();
            if !keys.is_empty() {
                pre.push_str(", ");
            }
            pre.push_str("\"prices\": ");
            plain.push('}');
            LineTemplates {
                pre: Rc::from(pre),
                post: Rc::from("}"),
                plain: Some(Rc::from(plain)),
                had_prices: false,
            }
        }
    }
}

impl Line {
    pub fn from_raw(pairs: &[(Cow<'_, str>, &RawValue)]) -> Rc<Line> {
        let collapsed = collapse_raw_pairs(pairs);
        let slice = collapsed.as_deref().unwrap_or(pairs);

        // The line's own id, pre-scanned so embedded v2 prices
        // (which carry no "line" key) can be injected with it
        // regardless of key order. A no-op for v1 prices, which
        // always carry their own "line" key.
        let own_id: Option<Value> = slice
            .iter()
            .find(|(k, _)| k.as_ref() == "id")
            .map(|(_, v)| scalar_from_raw(v));

        let mut id = Value::Null;
        let mut event = Value::Null;
        let mut typ = Value::Null;
        let mut period = Value::Null;
        let mut team = Value::Null;
        let mut player = Value::Null;
        let mut strike = Value::Null;
        let mut prices = Vec::new();
        let mut keys = Vec::with_capacity(slice.len());
        let mut extra = Vec::new();

        for (k, val) in slice {
            match k.as_ref() {
                "id" => {
                    id = scalar_from_raw(val);
                    keys.push(LineKey::Id);
                }
                "event" => {
                    event = scalar_from_raw(val);
                    keys.push(LineKey::Event);
                }
                "type" => {
                    typ = scalar_from_raw(val);
                    keys.push(LineKey::Type);
                }
                "period" => {
                    period = scalar_from_raw(val);
                    keys.push(LineKey::Period);
                }
                "team" => {
                    team = scalar_from_raw(val);
                    keys.push(LineKey::Team);
                }
                "player" => {
                    player = scalar_from_raw(val);
                    keys.push(LineKey::Player);
                }
                "line" => {
                    strike = scalar_from_raw(val);
                    keys.push(LineKey::Line);
                }
                "prices" => {
                    let s = val.get();
                    if s.starts_with('[') {
                        let items: Vec<RawPrice<'_>> = serde_json::from_str(s).unwrap_or_else(|_| {
                            panic!(
                                "non-object price in stream record (CPython AttributeError case)"
                            )
                        });
                        prices = items
                            .iter()
                            .map(|rp| Price::from_raw_inject(&rp.0, own_id.clone()))
                            .collect();
                    }
                    keys.push(LineKey::Prices);
                }
                other => {
                    let idx = extra.len() as u32;
                    extra.push((other.to_string(), scalar_from_raw(val)));
                    keys.push(LineKey::Extra(idx));
                }
            }
        }
        Rc::new(Line {
            id,
            event,
            typ,
            period,
            team,
            player,
            strike,
            key_count: slice.len(),
            prices: RefCell::new(prices),
            idx: RefCell::new(IdxState::Unbuilt),
            cache: RefCell::new(LineCache::Deferred { keys, extra }),
        })
    }

    pub fn from_sj(v: &serde_json::Value) -> Rc<Line> {
        match v {
            serde_json::Value::Object(m) => {
                // Own id pre-scanned for the embedded-price
                // injection, as in from_raw.
                let own_id: Option<Value> =
                    m.get("id").map(from_sj_ref);
                let mut id = Value::Null;
                let mut event = Value::Null;
                let mut typ = Value::Null;
                let mut period = Value::Null;
                let mut team = Value::Null;
                let mut player = Value::Null;
                let mut strike = Value::Null;
                let mut prices = Vec::new();
                let mut keys = Vec::with_capacity(m.len());
                let mut extra = Vec::new();

                for (k, val) in m.iter() {
                    match k.as_str() {
                        "id" => {
                            id = from_sj_ref(val);
                            keys.push(LineKey::Id);
                        }
                        "event" => {
                            event = from_sj_ref(val);
                            keys.push(LineKey::Event);
                        }
                        "type" => {
                            typ = from_sj_ref(val);
                            keys.push(LineKey::Type);
                        }
                        "period" => {
                            period = from_sj_ref(val);
                            keys.push(LineKey::Period);
                        }
                        "team" => {
                            team = from_sj_ref(val);
                            keys.push(LineKey::Team);
                        }
                        "player" => {
                            player = from_sj_ref(val);
                            keys.push(LineKey::Player);
                        }
                        "line" => {
                            strike = from_sj_ref(val);
                            keys.push(LineKey::Line);
                        }
                        "prices" => {
                            if let serde_json::Value::Array(items) = val {
                                prices = items
                                    .iter()
                                    .map(|it| {
                                        Price::from_sj_inject(it, own_id.clone())
                                    })
                                    .collect();
                            }
                            // Missing/null prices read as [] everywhere in
                            // the reference. A non-array truthy "prices"
                            // would crash CPython iteration downstream;
                            // it does not occur in this feed.
                            keys.push(LineKey::Prices);
                        }
                        other => {
                            let idx = extra.len() as u32;
                            extra.push((other.to_string(), from_sj_ref(val)));
                            keys.push(LineKey::Extra(idx));
                        }
                    }
                }
                Rc::new(Line {
                    id,
                    event,
                    typ,
                    period,
                    team,
                    player,
                    strike,
                    key_count: m.len(),
                    prices: RefCell::new(prices),
                    idx: RefCell::new(IdxState::Unbuilt),
                    cache: RefCell::new(LineCache::Deferred { keys, extra }),
                })
            }
            _ => panic!("non-object line in stream record (CPython TypeError case)"),
        }
    }

    /// Append this line's cache representation to `out`, lazily
    /// building and memoizing both line template segments and
    /// per-price formatted texts on first use.
    pub fn write_cache_text(&self, out: &mut String) {
        let mut cache = self.cache.borrow_mut();
        if let LineCache::Deferred { keys, extra } = &*cache {
            let ready = build_line_templates(self, keys, extra);
            *cache = LineCache::Ready(ready);
        }
        let t = match &*cache {
            LineCache::Ready(t) => t,
            LineCache::Deferred { .. } => unreachable!(),
        };
        let prices = self.prices.borrow();
        if prices.is_empty() && !t.had_prices {
            out.push_str(t.plain.as_deref().unwrap_or(&t.pre));
            return;
        }
        out.push_str(&t.pre);
        out.push('[');
        for (i, p) in prices.iter().enumerate() {
            if i > 0 {
                out.push_str(", ");
            }
            p.write_cache_text(out);
        }
        out.push(']');
        out.push_str(&t.post);
    }

    #[cfg(test)]
    pub fn is_cache_memoized(&self) -> bool {
        matches!(&*self.cache.borrow(), LineCache::Ready(_))
    }

    #[cfg(test)]
    pub fn cache_pre_ptr(&self) -> Option<*const str> {
        match &*self.cache.borrow() {
            LineCache::Ready(t) => Some(Rc::as_ptr(&t.pre)),
            _ => None,
        }
    }

    /// CPython truthiness of the line dict.
    pub fn truthy(&self) -> bool {
        self.key_count > 0
    }
}

/// Build the line's price index if it has not been built yet
/// (BoardState._index_build, run lazily by price_index in the
/// reference). Returns true when the line has a usable index.
pub fn ensure_index(line: &Line) -> bool {
    {
        let idx = line.idx.borrow();
        match &*idx {
            IdxState::Built(_) => return true,
            IdxState::Bad => return false,
            IdxState::Unbuilt => {}
        }
    }
    let mut m: FxIndexMap<(PyKey, PyKey), Rc<Price>> = FxIndexMap::default();
    for p in line.prices.borrow().iter() {
        let k = p.key();
        if m.contains_key(&k) {
            *line.idx.borrow_mut() = IdxState::Bad;
            return false;
        }
        m.insert(k, p.clone());
    }
    *line.idx.borrow_mut() = IdxState::Built(m);
    true
}

/// Run `f` over the line's price index (building it first if
/// needed), or return None when the line is legacy-only. This is
/// BoardState.price_index without copying the map: the reference
/// hands out its live dict, and every scan here is read-only
/// while it runs (emit_price's own index read nests as a second
/// immutable borrow, which RefCell permits).
pub fn with_index<R>(
    line: &Line,
    f: impl FnOnce(&FxIndexMap<(PyKey, PyKey), Rc<Price>>) -> R,
) -> Option<R> {
    if !ensure_index(line) {
        return None;
    }
    let idx = line.idx.borrow();
    match &*idx {
        IdxState::Built(m) => Some(f(m)),
        _ => None,
    }
}

/// BoardState._idx_set. Returns false when the caller must run
/// the legacy list-filter path (legacy-only line, or a detected
/// index/list desync, which also marks the line legacy-only).
fn idx_set(line: &Line, p: Rc<Price>) -> bool {
    if !ensure_index(line) {
        return false;
    }
    let key = p.key();
    let mut idx_ref = line.idx.borrow_mut();
    let idx = match &mut *idx_ref {
        IdxState::Built(m) => m,
        _ => return false,
    };
    let old = idx.get(&key).cloned();
    if let Some(old_rc) = old {
        let mut prices = line.prices.borrow_mut();
        match prices.iter().position(|x| Rc::ptr_eq(x, &old_rc)) {
            Some(i) => {
                prices.remove(i);
                prices.push(p.clone());
            }
            None => {
                // Index/list desync: mark legacy-only, let the
                // caller redo this apply the legacy way. The
                // reference returns False before mutating either.
                drop(prices);
                drop(idx_ref);
                *line.idx.borrow_mut() = IdxState::Bad;
                return false;
            }
        }
    } else {
        line.prices.borrow_mut().push(p.clone());
    }
    // Move-to-end in the index as well: the legacy apply moves
    // the touched key to the end of the prices list, and the
    // index's insertion order must mirror the list exactly.
    idx.shift_remove(&key);
    idx.insert(key, p);
    true
}

/// BoardState._idx_remove. False -> caller runs the legacy filter.
fn idx_remove(line: &Line, key: &(PyKey, PyKey)) -> bool {
    if !ensure_index(line) {
        return false;
    }
    let mut idx_ref = line.idx.borrow_mut();
    let idx = match &mut *idx_ref {
        IdxState::Built(m) => m,
        _ => return false,
    };
    let old = match idx.get(key) {
        None => return true, // not held; the list is already right
        Some(o) => o.clone(),
    };
    let mut prices = line.prices.borrow_mut();
    match prices.iter().position(|x| Rc::ptr_eq(x, &old)) {
        Some(i) => {
            prices.remove(i);
            drop(prices);
            idx.shift_remove(key);
            true
        }
        None => {
            drop(prices);
            drop(idx_ref);
            *line.idx.borrow_mut() = IdxState::Bad;
            false
        }
    }
}

/// A parsed stream message (the record's "msg" object), reduced
/// to the parts the witness and BoardState read.
#[derive(Default)]
pub struct Msg {
    pub typ: Value,
    /// BoardState live/seq bookkeeping fields (cache payload
    /// fidelity only; never read for tape emission).
    pub live: Value,
    pub seq: Value,
    pub removed: Vec<Value>,
    pub lines: Vec<Rc<Line>>,
    pub prices: Vec<Rc<Price>>,
    pub removed_prices: Vec<Rc<Price>>,
    /// v2 heartbeat "books" map: exchange -> its newest book_ts,
    /// in wire order. Empty on every v1 message and on v2
    /// non-heartbeats.
    pub books: Vec<(String, Value)>,
}

impl Msg {
    pub fn from_raw(raw: &RawMsg<'_>) -> Msg {
        let mut msg = Msg {
            typ: raw.typ.map(scalar_from_raw).unwrap_or(Value::Null),
            live: raw.live.map(scalar_from_raw).unwrap_or(Value::Null),
            seq: raw.seq.map(scalar_from_raw).unwrap_or(Value::Null),
            ..Default::default()
        };
        if let Some(rem) = raw.removed {
            let s = rem.get();
            if s.starts_with('[') {
                if let Ok(items) = serde_json::from_str::<Vec<&RawValue>>(s) {
                    msg.removed = items.into_iter().map(scalar_from_raw).collect();
                }
            }
        }
        if let Some(lines) = raw.lines {
            let s = lines.get();
            if s.starts_with('[') {
                let items: Vec<RawLine<'_>> = serde_json::from_str(s).unwrap_or_else(|_| {
                    panic!("non-object line in stream record (CPython TypeError case)")
                });
                msg.lines = items.iter().map(|rl| Line::from_raw(&rl.0)).collect();
            }
        }
        if let Some(prices) = raw.prices {
            let s = prices.get();
            if s.starts_with('[') {
                let items: Vec<RawPrice<'_>> = serde_json::from_str(s).unwrap_or_else(|_| {
                    panic!("non-object price in stream record (CPython AttributeError case)")
                });
                msg.prices = items.iter().map(|rp| Price::from_raw(&rp.0)).collect();
            } else if s.starts_with('{') {
                // v2 shape: prices is an object keyed by line
                // id. Each price takes its line from its key.
                // This branch cannot misfire on v1, whose prices
                // is always an array.
                let map: RawPriceMap<'_> = serde_json::from_str(s).unwrap_or_else(|_| {
                    panic!("non-object price in stream record (CPython AttributeError case)")
                });
                for (line_id, arr) in &map.0 {
                    let a = arr.get();
                    if !a.starts_with('[') {
                        continue;
                    }
                    let items: Vec<RawPrice<'_>> =
                        serde_json::from_str(a).unwrap_or_else(|_| {
                            panic!(
                                "non-object price in stream record (CPython AttributeError case)"
                            )
                        });
                    let inject = Some(Value::str_of(line_id.as_ref()));
                    msg.prices.extend(
                        items
                            .iter()
                            .map(|rp| Price::from_raw_inject(&rp.0, inject.clone())),
                    );
                }
            }
        }
        if let Some(books) = raw.books {
            let s = books.get();
            if s.starts_with('{') {
                if let Ok(m) = serde_json::from_str::<SjMap>(s) {
                    msg.books = m
                        .iter()
                        .map(|(k, v)| (k.clone(), from_sj_ref(v)))
                        .collect();
                }
            }
        }
        if let Some(rps) = raw.removed_prices {
            let s = rps.get();
            if s.starts_with('[') {
                let items: Vec<RawPrice<'_>> = serde_json::from_str(s).unwrap_or_else(|_| {
                    panic!("non-object price in stream record (CPython AttributeError case)")
                });
                msg.removed_prices = items.iter().map(|rp| Price::from_raw(&rp.0)).collect();
            }
        }
        msg
    }

    pub fn from_sj(v: &serde_json::Value) -> Msg {
        let mut msg = Msg {
            typ: match v {
                serde_json::Value::Object(m) => sj_field(m, "type"),
                _ => Value::Null,
            },
            live: match v {
                serde_json::Value::Object(m) => sj_field(m, "live"),
                _ => Value::Null,
            },
            seq: match v {
                serde_json::Value::Object(m) => sj_field(m, "seq"),
                _ => Value::Null,
            },
            ..Default::default()
        };
        let m = match v {
            serde_json::Value::Object(m) => m,
            _ => return msg,
        };
        if let Some(serde_json::Value::Array(items)) = m.get("removed") {
            msg.removed = items.iter().map(from_sj_ref).collect();
        }
        if let Some(serde_json::Value::Array(items)) = m.get("lines") {
            msg.lines = items.iter().map(Line::from_sj).collect();
        }
        match m.get("prices") {
            Some(serde_json::Value::Array(items)) => {
                msg.prices = items.iter().map(Price::from_sj).collect();
            }
            Some(serde_json::Value::Object(pmap)) => {
                // v2 shape, as in from_raw.
                for (line_id, arr) in pmap.iter() {
                    if let serde_json::Value::Array(items) = arr {
                        let inject = Some(Value::str_of(line_id));
                        msg.prices.extend(
                            items
                                .iter()
                                .map(|it| Price::from_sj_inject(it, inject.clone())),
                        );
                    }
                }
            }
            _ => {}
        }
        if let Some(serde_json::Value::Object(bmap)) = m.get("books") {
            msg.books = bmap
                .iter()
                .map(|(k, v)| (k.clone(), from_sj_ref(v)))
                .collect();
        }
        if let Some(serde_json::Value::Array(items)) = m.get("removed_prices") {
            msg.removed_prices = items.iter().map(Price::from_sj).collect();
        }
        msg
    }

    pub fn type_is(&self, s: &str) -> bool {
        matches!(&self.typ, Value::Str(t) if t.as_ref() == s)
    }
}

/// One raw stream record: recv stamps plus the message.
pub struct Record {
    pub recv_t: Value,
    pub recv_utc: Value,
    pub msg: Msg,
}

impl Record {
    pub fn from_raw(raw: &RawRecord<'_>) -> Record {
        Record {
            recv_t: raw.recv_t.map(scalar_from_raw).unwrap_or(Value::Null),
            recv_utc: raw.recv_utc.map(scalar_from_raw).unwrap_or(Value::Null),
            msg: Msg::from_raw(&raw.msg),
        }
    }

    pub fn from_sj(v: &serde_json::Value) -> Record {
        let (recv_t, recv_utc, msg) = match v {
            serde_json::Value::Object(m) => {
                let msg = match m.get("msg") {
                    Some(mm @ serde_json::Value::Object(_)) => Msg::from_sj(mm),
                    // Missing/null msg reads as {} in the
                    // reference (`rec.get("msg") or {}`), a
                    // no-op message.
                    _ => Msg::default(),
                };
                (sj_field(m, "recv_t"), sj_field(m, "recv_utc"), msg)
            }
            _ => (Value::Null, Value::Null, Msg::default()),
        };
        Record {
            recv_t,
            recv_utc,
            msg,
        }
    }
}

/// Port of bestbook_query.BoardState, including the live/seq
/// bookkeeping (BoardState.apply updates them from any
/// snapshot/update/heartbeat/resync message whose live/seq is
/// not None). They never influence the tape; they exist so the
/// board-cache payload the port saves carries the same values
/// the reference's save_cache writes.
#[derive(Default)]
pub struct BoardState {
    pub lines: FxIndexMap<PyKey, Rc<Line>>,
    pub live: Value,
    pub seq: Value,
    /// v2 exchange freshness: the newest book_ts per exchange,
    /// merged from every v2 heartbeat's "books" map (wire order
    /// preserved). This is the v2 replacement for judging
    /// exchange liveness from per-price book_ts ages: under v2 a
    /// price's book_ts stops refreshing while its value stands,
    /// so the heartbeat map is the only live freshness signal
    /// for kalshi / novig / novigp / polymarket / px. The
    /// follower publishes it in state.json and in
    /// bestbook_books_freshness.json (see main.rs). Always empty
    /// on a v1-only board.
    pub books: Vec<(String, Value)>,
    /// Line ids mutated since the last board-store delta flush
    /// (OPS-232 Build 1, Item 2).
    pub dirty: FxHashSet<PyKey>,
}

impl BoardState {
    pub fn drain_dirty(&mut self) -> Vec<PyKey> {
        self.dirty.drain().collect()
    }

    pub fn apply_line(&mut self, line: Rc<Line>) {
        let k = PyKey::from_value(&line.id);
        self.dirty.insert(k.clone());
        self.lines.insert(k, line.clone());
        // _apply_line discards any legacy-only mark and rebuilds
        // the index from the line's own list.
        ensure_index(&line);
    }

    pub fn apply_price(&mut self, p: &Rc<Price>) {
        let k = PyKey::from_value(&p.line_ref);
        let line = match self.lines.get(&k) {
            Some(l) => l.clone(),
            None => return,
        };
        self.dirty.insert(k);
        if idx_set(&line, p.clone()) {
            return;
        }
        let mut prices = line.prices.borrow_mut();
        prices.retain(|x| !(py_eq(&x.book, &p.book) && py_eq(&x.side, &p.side)));
        prices.push(p.clone());
    }

    pub fn apply(&mut self, msg: &Msg) {
        // BoardState.apply: live/seq update first, for all four
        // message types, whenever the field is present and not
        // None (a JSON false or 0 still counts as a value).
        if msg.type_is("snapshot")
            || msg.type_is("update")
            || msg.type_is("heartbeat")
            || msg.type_is("resync")
        {
            if !matches!(msg.live, Value::Null) {
                self.live = msg.live.clone();
            }
            if !matches!(msg.seq, Value::Null) {
                self.seq = msg.seq.clone();
            }
        }
        if msg.type_is("heartbeat") {
            // v2 books map: merge by exchange name, preserving
            // first-seen order. A heartbeat lists every exchange
            // it knows; merging (rather than replacing) keeps a
            // name a later heartbeat happens to omit.
            for (name, ts) in &msg.books {
                match self.books.iter_mut().find(|(n, _)| n == name) {
                    Some(slot) => slot.1 = ts.clone(),
                    None => self.books.push((name.clone(), ts.clone())),
                }
            }
        }
        if msg.type_is("resync") {
            for k in self.lines.keys() {
                self.dirty.insert(k.clone());
            }
            self.lines.clear();
            return;
        }
        if !(msg.type_is("snapshot") || msg.type_is("update")) {
            return;
        }
        for lid in &msg.removed {
            let k = PyKey::from_value(lid);
            self.dirty.insert(k.clone());
            self.lines.shift_remove(&k);
        }
        for line in &msg.lines {
            self.apply_line(line.clone());
        }
        for p in &msg.prices {
            self.dirty.insert(PyKey::from_value(&p.line_ref));
            self.apply_price(p);
        }
        for p in &msg.removed_prices {
            let k = PyKey::from_value(&p.line_ref);
            self.dirty.insert(k.clone());
            let line = match self.lines.get(&k) {
                Some(l) => l.clone(),
                None => continue,
            };
            if idx_remove(&line, &p.key()) {
                continue;
            }
            let mut prices = line.prices.borrow_mut();
            prices.retain(|x| !(py_eq(&x.book, &p.book) && py_eq(&x.side, &p.side)));
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn canonical_price_is_lazy_and_memoized() {
        let sj: serde_json::Value = serde_json::from_str(
            r#"{"american": 24900, "book": "px", "book_ts": 1798331834841, "decimal": 250.0, "fee": 0.0199, "line": "L1", "prob": 0.004, "side": "no", "since": 1798330733363, "size": 3112.4}"#,
        )
        .unwrap();
        let p = Price::from_sj(&sj);
        assert!(!p.is_cache_memoized());
        assert!(matches!(p.repr, PriceRepr::Canonical(_)));

        let mut out1 = String::new();
        p.write_cache_text(&mut out1);
        assert!(p.is_cache_memoized());
        let ptr1 = p.cache_text_ptr().unwrap();
        assert_eq!(
            out1,
            r#"{"american": 24900, "book": "px", "book_ts": 1798331834841, "decimal": 250.0, "fee": 0.0199, "line": "L1", "prob": 0.004, "side": "no", "since": 1798330733363, "size": 3112.4}"#
        );

        let mut out2 = String::new();
        p.write_cache_text(&mut out2);
        assert_eq!(out2, out1);
        assert_eq!(p.cache_text_ptr().unwrap(), ptr1);
    }

    #[test]
    fn reordered_and_subset_price_is_lazy_and_preserves_order() {
        let sj: serde_json::Value = serde_json::from_str(
            r#"{"side": "yes", "book": "dk", "line": "L1", "prob": null}"#,
        )
        .unwrap();
        let p = Price::from_sj(&sj);
        assert!(!p.is_cache_memoized());
        assert!(matches!(p.repr, PriceRepr::Custom(_)));

        let mut out1 = String::new();
        p.write_cache_text(&mut out1);
        assert!(p.is_cache_memoized());
        let ptr1 = p.cache_text_ptr().unwrap();
        // Missing keys are omitted; explicit null is preserved; order preserved.
        assert_eq!(
            out1,
            r#"{"side": "yes", "book": "dk", "line": "L1", "prob": null}"#
        );

        let mut out2 = String::new();
        p.write_cache_text(&mut out2);
        assert_eq!(out2, out1);
        assert_eq!(p.cache_text_ptr().unwrap(), ptr1);
    }

    #[test]
    fn non_scalar_known_field_price_matches_py_dumps() {
        let sj: serde_json::Value = serde_json::from_str(
            r#"{"american": -110, "book": "dk", "book_ts": 1, "decimal": 1.9, "fee": [1, 2], "line": "L1", "prob": 0.5, "side": "yes", "since": 2, "size": {"a": 1}}"#,
        )
        .unwrap();
        let p = Price::from_sj(&sj);
        assert!(!p.is_cache_memoized());
        assert!(matches!(p.repr, PriceRepr::Canonical(_)));
        let mut out = String::new();
        p.write_cache_text(&mut out);
        assert_eq!(
            out,
            r#"{"american": -110, "book": "dk", "book_ts": 1, "decimal": 1.9, "fee": [1, 2], "line": "L1", "prob": 0.5, "side": "yes", "since": 2, "size": {"a": 1}}"#
        );
    }

    #[test]
    fn extra_key_price_falls_back_byte_identically() {
        let sj: serde_json::Value = serde_json::from_str(
            r#"{"book": "dk", "side": "yes", "prob": 0.5, "extra": [1, "café"]}"#,
        )
        .unwrap();
        let p = Price::from_sj(&sj);
        assert!(!p.is_cache_memoized());
        assert!(matches!(p.repr, PriceRepr::Custom(_)));
        let mut out = String::new();
        p.write_cache_text(&mut out);
        assert!(p.is_cache_memoized());
        assert_eq!(
            out,
            r#"{"book": "dk", "side": "yes", "prob": 0.5, "extra": [1, "caf\u00e9"]}"#
        );
    }

    #[test]
    fn line_template_is_lazy_memoized_and_handles_edge_shapes() {
        let sj: serde_json::Value = serde_json::from_str(
            r#"{"event": "nba:X", "id": "L1", "line": null, "outcomes": [{"name": "A", "side": "yes"}], "period": "full", "prices": [{"american": 100, "book": "dk", "book_ts": 1, "decimal": 2.0, "fee": 0, "line": "L1", "prob": 0.5, "side": "yes", "since": 1, "size": 10}], "team": null, "type": "moneyline"}"#,
        )
        .unwrap();
        let line = Line::from_sj(&sj);
        assert!(!line.is_cache_memoized());
        assert!(!line.prices.borrow()[0].is_cache_memoized());

        let mut out1 = String::new();
        line.write_cache_text(&mut out1);
        assert!(line.is_cache_memoized());
        assert!(line.prices.borrow()[0].is_cache_memoized());
        let pre_ptr = line.cache_pre_ptr().unwrap();
        let expected_before = r#"{"event": "nba:X", "id": "L1", "line": null, "outcomes": [{"name": "A", "side": "yes"}], "period": "full", "prices": [{"american": 100, "book": "dk", "book_ts": 1, "decimal": 2.0, "fee": 0, "line": "L1", "prob": 0.5, "side": "yes", "since": 1, "size": 10}], "team": null, "type": "moneyline"}"#;
        assert_eq!(out1, expected_before);

        // Second save reuses memoized template even after prices change.
        let p2_sj: serde_json::Value = serde_json::from_str(
            r#"{"book": "fd", "side": "no", "line": "L1"}"#,
        )
        .unwrap();
        line.prices.borrow_mut().push(Price::from_sj(&p2_sj));
        let mut out2 = String::new();
        line.write_cache_text(&mut out2);
        assert_eq!(line.cache_pre_ptr().unwrap(), pre_ptr);
        assert_eq!(
            out2,
            r#"{"event": "nba:X", "id": "L1", "line": null, "outcomes": [{"name": "A", "side": "yes"}], "period": "full", "prices": [{"american": 100, "book": "dk", "book_ts": 1, "decimal": 2.0, "fee": 0, "line": "L1", "prob": 0.5, "side": "yes", "since": 1, "size": 10}, {"book": "fd", "side": "no", "line": "L1"}], "team": null, "type": "moneyline"}"#
        );

        // Line without "prices" key stays plain while empty, appends "prices" once populated.
        let sj_no_prices: serde_json::Value =
            serde_json::from_str(r#"{"event": "nba:X", "id": "L2", "k\u00e9y": 1}"#).unwrap();
        let line2 = Line::from_sj(&sj_no_prices);
        assert!(!line2.is_cache_memoized());
        let mut s_empty = String::new();
        line2.write_cache_text(&mut s_empty);
        assert_eq!(s_empty, r#"{"event": "nba:X", "id": "L2", "k\u00e9y": 1}"#);
        line2.prices.borrow_mut().push(Price::from_sj(&p2_sj));
        let mut s_with_p = String::new();
        line2.write_cache_text(&mut s_with_p);
        assert_eq!(
            s_with_p,
            r#"{"event": "nba:X", "id": "L2", "k\u00e9y": 1, "prices": [{"book": "fd", "side": "no", "line": "L1"}]}"#
        );

        // Line with explicit null prices keeps "prices": [].
        let sj_null_prices: serde_json::Value =
            serde_json::from_str(r#"{"id": "L3", "prices": null}"#).unwrap();
        let line3 = Line::from_sj(&sj_null_prices);
        let mut s_null = String::new();
        line3.write_cache_text(&mut s_null);
        assert_eq!(s_null, r#"{"id": "L3", "prices": []}"#);

        // Empty line object.
        let sj_empty: serde_json::Value = serde_json::from_str(r#"{}"#).unwrap();
        let line4 = Line::from_sj(&sj_empty);
        let mut s_empty_obj = String::new();
        line4.write_cache_text(&mut s_empty_obj);
        assert_eq!(s_empty_obj, "{}");
    }

    #[test]
    fn raw_parse_matches_dom_and_collapses_duplicates() {
        let json = r#"{"recv_t": 1e2, "recv_utc": "2026-12-27T00:00:00Z", "extra": [1,2,3], "msg": {"type": "update", "live": true, "seq": 123456789012345678901234567890, "removed": ["L9"], "lines": [{"id": "L1", "event": "nba:X", "id": "L2", "prices": [{"american": -110, "book": "dk", "book_ts": 1, "decimal": 1.9, "fee": 0, "line": "L2", "prob": 0.5, "side": "yes", "since": 2, "size": 10, "american": 100}]}], "prices": [{"book": "fd", "side": "no", "book": "mgm", "prob": -0}], "removed_prices": [{"book": "dk", "side": "yes", "line": "L2"}]}}"#;
        let rr: RawRecord<'_> = serde_json::from_slice(json.as_bytes()).unwrap();
        let rec = Record::from_raw(&rr);

        let mut rt = String::new();
        py_dumps(&rec.recv_t, &mut rt);
        assert_eq!(rt, "100.0");
        assert!(rec.msg.type_is("update"));
        let mut seq = String::new();
        py_dumps(&rec.msg.seq, &mut seq);
        assert_eq!(seq, "123456789012345678901234567890");
        assert_eq!(rec.msg.lines.len(), 1);
        assert_eq!(rec.msg.lines[0].key_count, 3);

        // Duplicate key collapsed at first position -> still Canonical!
        let p = &rec.msg.lines[0].prices.borrow()[0];
        assert!(matches!(p.repr, PriceRepr::Canonical(_)));
        let mut p_out = String::new();
        p.write_cache_text(&mut p_out);
        assert_eq!(
            p_out,
            r#"{"american": 100, "book": "dk", "book_ts": 1, "decimal": 1.9, "fee": 0, "line": "L2", "prob": 0.5, "side": "yes", "since": 2, "size": 10}"#
        );

        let mut line_out = String::new();
        rec.msg.lines[0].write_cache_text(&mut line_out);
        assert_eq!(
            line_out,
            r#"{"id": "L2", "event": "nba:X", "prices": [{"american": 100, "book": "dk", "book_ts": 1, "decimal": 1.9, "fee": 0, "line": "L2", "prob": 0.5, "side": "yes", "since": 2, "size": 10}]}"#
        );

        // Non-canonical duplicate price collapsed at first position.
        let p2 = &rec.msg.prices[0];
        assert!(matches!(p2.repr, PriceRepr::Custom(_)));
        let mut p2_out = String::new();
        p2.write_cache_text(&mut p2_out);
        assert_eq!(p2_out, r#"{"book": "mgm", "side": "no", "prob": 0}"#);
    }

    #[test]
    fn raw_parse_lenient_on_non_map_and_non_array() {
        for json in [
            "null",
            "123",
            "[1, 2, 3]",
            r#""hello""#,
            r#"{"msg": null}"#,
            r#"{"msg": "nope"}"#,
            r#"{"msg": [1, 2]}"#,
            r#"{"msg": {"type": "update", "removed": "x", "lines": 123, "prices": null, "removed_prices": {}}}"#,
        ] {
            let rr: RawRecord<'_> = serde_json::from_slice(json.as_bytes()).unwrap();
            let rec = Record::from_raw(&rr);
            assert!(rec.msg.lines.is_empty());
            assert!(rec.msg.prices.is_empty());
            assert!(rec.msg.removed_prices.is_empty());
            assert!(rec.msg.removed.is_empty());
        }
    }

    #[test]
    fn v2_update_prices_object_injects_line_and_derives() {
        // A v2 update: prices is an object keyed by line id.
        // The polymarket (exchange) price carries no american,
        // no decimal, no line; the fd (sportsbook) price
        // carries american but no decimal or line.
        let json = r#"{"recv_t": 1.5, "recv_utc": "2026-12-27T23:03:40Z", "msg": {"type": "update", "seq": 43778, "prices": {"nba:X/spread/full/MIL/-6.5": [{"book": "polymarket", "book_ts": 1798414533488, "fee": 0.0182, "prob": 0.21, "side": "yes", "since": 1798414520331, "size": 46.05}, {"american": -110, "book": "fd", "prob": 0.5238, "side": "yes", "since": 1798414520331}]}, "removed_prices": [{"book": "dkp", "line": "nba:X/player_points/full/a b/35.5", "side": "yes"}]}}"#;
        let rr: RawRecord<'_> = serde_json::from_slice(json.as_bytes()).unwrap();
        let rec = Record::from_raw(&rr);
        assert_eq!(rec.msg.prices.len(), 2);

        let px = &rec.msg.prices[0];
        // Line injected from the prices-object key.
        match &px.line_ref {
            Value::Str(s) => assert_eq!(&**s, "nba:X/spread/full/MIL/-6.5"),
            other => panic!("expected injected line, got {other:?}"),
        }
        // decimal = 1 / 0.21; american derived from prob
        // (0.21 < 0.5 -> +(100 * 0.79 / 0.21) = 376.19 -> 376).
        match &px.decimal {
            Value::Float(f) => assert!((f - 1.0 / 0.21).abs() < 1e-12),
            other => panic!("expected derived decimal, got {other:?}"),
        }
        match &px.american {
            Value::Int(s) => assert_eq!(s, "376"),
            other => panic!("expected derived american, got {other:?}"),
        }
        // The cache pair list keeps the wire shape: no line,
        // no decimal, no american keys appear.
        let mut px_text = String::new();
        px.write_cache_text(&mut px_text);
        assert_eq!(
            px_text,
            r#"{"book": "polymarket", "book_ts": 1798414533488, "fee": 0.0182, "prob": 0.21, "side": "yes", "since": 1798414520331, "size": 46.05}"#
        );

        let fd = &rec.msg.prices[1];
        // Wire american kept; decimal still derived (v2 drops
        // it for sportsbooks too): 1 / 0.5238.
        match &fd.american {
            Value::Int(s) => assert_eq!(s, "-110"),
            other => panic!("expected wire american, got {other:?}"),
        }
        match &fd.decimal {
            Value::Float(f) => assert!((f - 1.0 / 0.5238).abs() < 1e-12),
            other => panic!("expected derived decimal, got {other:?}"),
        }

        // removed_prices keep their v1 shape (book/line/side)
        // and are NOT derived (no prob to derive from).
        let rp = &rec.msg.removed_prices[0];
        match &rp.line_ref {
            Value::Str(s) => {
                assert_eq!(&**s, "nba:X/player_points/full/a b/35.5")
            }
            other => panic!("expected wire line, got {other:?}"),
        }
        assert!(rp.american.is_null());
        assert!(rp.decimal.is_null());
    }

    #[test]
    fn v2_line_embedded_prices_get_owning_line() {
        // A v2 whole-line resend: embedded prices lack "line";
        // they take the enclosing line's id, and sportsbook
        // prices still derive decimal.
        let json = r#"{"msg": {"type": "update", "lines": [{"event": "nba:X", "id": "L9", "prices": [{"american": 2000, "book": "fd", "prob": 0.0476, "side": "yes", "since": 1798413106713}]}]}}"#;
        let rr: RawRecord<'_> = serde_json::from_slice(json.as_bytes()).unwrap();
        let rec = Record::from_raw(&rr);
        let p = &rec.msg.lines[0].prices.borrow()[0];
        match &p.line_ref {
            Value::Str(s) => assert_eq!(&**s, "L9"),
            other => panic!("expected injected line, got {other:?}"),
        }
        match &p.decimal {
            Value::Float(f) => assert!((f - 1.0 / 0.0476).abs() < 1e-12),
            other => panic!("expected derived decimal, got {other:?}"),
        }
        match &p.american {
            Value::Int(s) => assert_eq!(s, "2000"),
            other => panic!("expected wire american, got {other:?}"),
        }
    }

    #[test]
    fn v1_price_with_line_key_is_never_derived() {
        // A v1-shaped price (carries "line") with explicit null
        // american/decimal passes through untouched, exactly as
        // the Python witness emits it.
        let sj: serde_json::Value = serde_json::from_str(
            r#"{"book": "px", "line": "L1", "prob": 0.25, "side": "yes", "american": null, "decimal": null}"#,
        )
        .unwrap();
        let p = Price::from_sj(&sj);
        assert!(p.american.is_null());
        assert!(p.decimal.is_null());
    }

    #[test]
    fn v2_heartbeat_books_merge_into_board_state() {
        let json = r#"{"msg": {"type": "heartbeat", "live": true, "seq": 43778, "ts": 1798414541173, "books": {"kalshi": 1798414539966, "px": 1798414540434}}}"#;
        let rr: RawRecord<'_> = serde_json::from_slice(json.as_bytes()).unwrap();
        let rec = Record::from_raw(&rr);
        let mut st = BoardState::default();
        st.apply(&rec.msg);
        assert_eq!(st.books.len(), 2);
        assert_eq!(st.books[0].0, "kalshi");
        // A later heartbeat updates in place and appends new
        // exchanges without dropping known ones.
        let json2 = r#"{"msg": {"type": "heartbeat", "live": true, "seq": 43779, "books": {"kalshi": 1798414600000, "novig": 1798414599999}}}"#;
        let rr2: RawRecord<'_> = serde_json::from_slice(json2.as_bytes()).unwrap();
        let rec2 = Record::from_raw(&rr2);
        st.apply(&rec2.msg);
        assert_eq!(st.books.len(), 3);
        match &st.books[0].1 {
            Value::Int(s) => assert_eq!(s, "1798414600000"),
            other => panic!("expected updated ts, got {other:?}"),
        }
        assert_eq!(st.books[1].0, "px");
        assert_eq!(st.books[2].0, "novig");
    }

    #[test]
    #[should_panic(expected = "non-object line in stream record (CPython TypeError case)")]
    fn raw_parse_panics_on_non_object_line() {
        let rr: RawRecord<'_> =
            serde_json::from_slice(br#"{"msg": {"type": "update", "lines": [123]}}"#).unwrap();
        let _ = Record::from_raw(&rr);
    }

    #[test]
    #[should_panic(expected = "non-object price in stream record (CPython AttributeError case)")]
    fn raw_parse_panics_on_non_object_price() {
        let rr: RawRecord<'_> =
            serde_json::from_slice(br#"{"msg": {"type": "update", "prices": ["bad"]}}"#).unwrap();
        let _ = Record::from_raw(&rr);
    }

    #[test]
    #[should_panic(expected = "non-object price in stream record (CPython AttributeError case)")]
    fn raw_parse_panics_on_non_object_line_price() {
        let rr: RawRecord<'_> = serde_json::from_slice(
            br#"{"msg": {"type": "update", "lines": [{"id": "L1", "prices": [null]}]}}"#,
        )
        .unwrap();
        let _ = Record::from_raw(&rr);
    }
}
