//! Borrowed, zero-DOM stream-record deserialization types.
//!
//! Each JSONL line is deserialized once into shapes whose values
//! are `&'a RawValue` spans pointing into the reusable line buffer.
//! Conversion into owned `Line` / `Price` / `Value` structures
//! happens only in `model.rs` (`from_raw`).
//!
//! Shapes mirror the leniency of the `from_sj` path:
//! - Non-object `Record` or `Msg` yields default (all `None`).
//! - Unknown keys on `Record` and `Msg` are consumed via
//!   `IgnoredAny`.
//! - Duplicate keys on `Record` and `Msg` overwrite the slot
//!   (last wins).
//! - Array fields on `Msg` (`removed`, `lines`, `prices`,
//!   `removed_prices`) are kept as `&'a RawValue` so non-array
//!   values are silently ignored in the second step rather than
//!   failing the whole record parse.
//! - `RawPairs<'a>` (`RawPrice` / `RawLine`) requires a JSON
//!   object and captures its entries in wire order as
//!   `(Cow<'a, str>, &'a RawValue)` pairs; duplicate-key collapse
//!   happens in `model.rs`.

use std::borrow::Cow;
use std::fmt;

use serde::de::{self, Deserialize, Deserializer, IgnoredAny, MapAccess, SeqAccess, Visitor};
use serde_json::value::RawValue;

/// String wrapper that borrows directly from the input buffer
/// when unescaped (`visit_borrowed_str`), falling back to
/// `Cow::Owned` only when `serde_json` had to unescape into its
/// scratch buffer.
pub struct CowStr<'a>(pub Cow<'a, str>);

impl<'a> Deserialize<'a> for CowStr<'a> {
    fn deserialize<D: Deserializer<'a>>(deserializer: D) -> Result<Self, D::Error> {
        struct CowStrVisitor;
        impl<'de> Visitor<'de> for CowStrVisitor {
            type Value = CowStr<'de>;

            fn expecting(&self, f: &mut fmt::Formatter) -> fmt::Result {
                f.write_str("a string")
            }

            fn visit_borrowed_str<E: de::Error>(self, v: &'de str) -> Result<Self::Value, E> {
                Ok(CowStr(Cow::Borrowed(v)))
            }

            fn visit_str<E: de::Error>(self, v: &str) -> Result<Self::Value, E> {
                Ok(CowStr(Cow::Owned(v.to_owned())))
            }

            fn visit_string<E: de::Error>(self, v: String) -> Result<Self::Value, E> {
                Ok(CowStr(Cow::Owned(v)))
            }
        }
        deserializer.deserialize_str(CowStrVisitor)
    }
}

/// Ordered key/raw-value pair list for a JSON object (price or
/// line). Errors on any non-object input so array callers can
/// translate that into the reference's loud panic.
#[derive(Debug)]
pub struct RawPairs<'a>(pub Vec<(Cow<'a, str>, &'a RawValue)>);

pub type RawPrice<'a> = RawPairs<'a>;
pub type RawLine<'a> = RawPairs<'a>;

impl<'a> Deserialize<'a> for RawPairs<'a> {
    fn deserialize<D: Deserializer<'a>>(deserializer: D) -> Result<Self, D::Error> {
        struct PairsVisitor;
        impl<'de> Visitor<'de> for PairsVisitor {
            type Value = RawPairs<'de>;

            fn expecting(&self, f: &mut fmt::Formatter) -> fmt::Result {
                f.write_str("a JSON object")
            }

            fn visit_map<M: MapAccess<'de>>(self, mut map: M) -> Result<Self::Value, M::Error> {
                let mut pairs = Vec::with_capacity(map.size_hint().unwrap_or(10));
                while let Some((k, v)) = map.next_entry::<CowStr<'de>, &'de RawValue>()? {
                    pairs.push((k.0, v));
                }
                Ok(RawPairs(pairs))
            }
        }
        deserializer.deserialize_map(PairsVisitor)
    }
}

/// A v2 update's `prices` object: line id -> that line's price
/// array, kept as ordered (line id, raw array) pairs so each
/// price can be parsed with its owning line id injected (v2
/// prices carry no "line" key of their own).
#[derive(Debug)]
pub struct RawPriceMap<'a>(pub Vec<(Cow<'a, str>, &'a RawValue)>);

impl<'a> Deserialize<'a> for RawPriceMap<'a> {
    fn deserialize<D: Deserializer<'a>>(deserializer: D) -> Result<Self, D::Error> {
        struct PriceMapVisitor;
        impl<'de> Visitor<'de> for PriceMapVisitor {
            type Value = RawPriceMap<'de>;

            fn expecting(&self, f: &mut fmt::Formatter) -> fmt::Result {
                f.write_str("a v2 prices object")
            }

            fn visit_map<M: MapAccess<'de>>(self, mut map: M) -> Result<Self::Value, M::Error> {
                let mut pairs = Vec::with_capacity(map.size_hint().unwrap_or(16));
                while let Some((k, v)) = map.next_entry::<CowStr<'de>, &'de RawValue>()? {
                    pairs.push((k.0, v));
                }
                Ok(RawPriceMap(pairs))
            }
        }
        deserializer.deserialize_map(PriceMapVisitor)
    }
}

#[derive(Default)]
pub struct RawMsg<'a> {
    pub typ: Option<&'a RawValue>,
    pub live: Option<&'a RawValue>,
    pub seq: Option<&'a RawValue>,
    pub removed: Option<&'a RawValue>,
    pub lines: Option<&'a RawValue>,
    pub prices: Option<&'a RawValue>,
    pub removed_prices: Option<&'a RawValue>,
    /// v2 heartbeat "books" map (exchange -> newest book_ts).
    /// Absent on v1 messages; ignored there exactly as the
    /// reference ignores unknown keys.
    pub books: Option<&'a RawValue>,
}

impl<'a> Deserialize<'a> for RawMsg<'a> {
    fn deserialize<D: Deserializer<'a>>(deserializer: D) -> Result<Self, D::Error> {
        struct RawMsgVisitor;
        impl<'de> Visitor<'de> for RawMsgVisitor {
            type Value = RawMsg<'de>;

            fn expecting(&self, f: &mut fmt::Formatter) -> fmt::Result {
                f.write_str("a msg value")
            }

            fn visit_bool<E: de::Error>(self, _: bool) -> Result<Self::Value, E> {
                Ok(RawMsg::default())
            }
            fn visit_i64<E: de::Error>(self, _: i64) -> Result<Self::Value, E> {
                Ok(RawMsg::default())
            }
            fn visit_u64<E: de::Error>(self, _: u64) -> Result<Self::Value, E> {
                Ok(RawMsg::default())
            }
            fn visit_i128<E: de::Error>(self, _: i128) -> Result<Self::Value, E> {
                Ok(RawMsg::default())
            }
            fn visit_u128<E: de::Error>(self, _: u128) -> Result<Self::Value, E> {
                Ok(RawMsg::default())
            }
            fn visit_f64<E: de::Error>(self, _: f64) -> Result<Self::Value, E> {
                Ok(RawMsg::default())
            }
            fn visit_str<E: de::Error>(self, _: &str) -> Result<Self::Value, E> {
                Ok(RawMsg::default())
            }
            fn visit_borrowed_str<E: de::Error>(self, _: &'de str) -> Result<Self::Value, E> {
                Ok(RawMsg::default())
            }
            fn visit_string<E: de::Error>(self, _: String) -> Result<Self::Value, E> {
                Ok(RawMsg::default())
            }
            fn visit_bytes<E: de::Error>(self, _: &[u8]) -> Result<Self::Value, E> {
                Ok(RawMsg::default())
            }
            fn visit_borrowed_bytes<E: de::Error>(self, _: &'de [u8]) -> Result<Self::Value, E> {
                Ok(RawMsg::default())
            }
            fn visit_byte_buf<E: de::Error>(self, _: Vec<u8>) -> Result<Self::Value, E> {
                Ok(RawMsg::default())
            }
            fn visit_none<E: de::Error>(self) -> Result<Self::Value, E> {
                Ok(RawMsg::default())
            }
            fn visit_unit<E: de::Error>(self) -> Result<Self::Value, E> {
                Ok(RawMsg::default())
            }
            fn visit_some<D: Deserializer<'de>>(self, d: D) -> Result<Self::Value, D::Error> {
                let _ = IgnoredAny::deserialize(d)?;
                Ok(RawMsg::default())
            }
            fn visit_seq<A: SeqAccess<'de>>(self, mut seq: A) -> Result<Self::Value, A::Error> {
                while seq.next_element::<IgnoredAny>()?.is_some() {}
                Ok(RawMsg::default())
            }

            fn visit_map<M: MapAccess<'de>>(self, mut map: M) -> Result<Self::Value, M::Error> {
                let mut msg = RawMsg::default();
                while let Some(k) = map.next_key::<CowStr<'de>>()? {
                    match k.0.as_ref() {
                        "type" => msg.typ = Some(map.next_value::<&'de RawValue>()?),
                        "live" => msg.live = Some(map.next_value::<&'de RawValue>()?),
                        "seq" => msg.seq = Some(map.next_value::<&'de RawValue>()?),
                        "removed" => msg.removed = Some(map.next_value::<&'de RawValue>()?),
                        "lines" => msg.lines = Some(map.next_value::<&'de RawValue>()?),
                        "prices" => msg.prices = Some(map.next_value::<&'de RawValue>()?),
                        "removed_prices" => {
                            msg.removed_prices = Some(map.next_value::<&'de RawValue>()?)
                        }
                        "books" => msg.books = Some(map.next_value::<&'de RawValue>()?),
                        _ => {
                            let _ = map.next_value::<IgnoredAny>()?;
                        }
                    }
                }
                Ok(msg)
            }
        }
        deserializer.deserialize_any(RawMsgVisitor)
    }
}

#[derive(Default)]
pub struct RawRecord<'a> {
    pub recv_t: Option<&'a RawValue>,
    pub recv_utc: Option<&'a RawValue>,
    pub msg: RawMsg<'a>,
}

impl<'a> Deserialize<'a> for RawRecord<'a> {
    fn deserialize<D: Deserializer<'a>>(deserializer: D) -> Result<Self, D::Error> {
        struct RawRecordVisitor;
        impl<'de> Visitor<'de> for RawRecordVisitor {
            type Value = RawRecord<'de>;

            fn expecting(&self, f: &mut fmt::Formatter) -> fmt::Result {
                f.write_str("a record value")
            }

            fn visit_bool<E: de::Error>(self, _: bool) -> Result<Self::Value, E> {
                Ok(RawRecord::default())
            }
            fn visit_i64<E: de::Error>(self, _: i64) -> Result<Self::Value, E> {
                Ok(RawRecord::default())
            }
            fn visit_u64<E: de::Error>(self, _: u64) -> Result<Self::Value, E> {
                Ok(RawRecord::default())
            }
            fn visit_i128<E: de::Error>(self, _: i128) -> Result<Self::Value, E> {
                Ok(RawRecord::default())
            }
            fn visit_u128<E: de::Error>(self, _: u128) -> Result<Self::Value, E> {
                Ok(RawRecord::default())
            }
            fn visit_f64<E: de::Error>(self, _: f64) -> Result<Self::Value, E> {
                Ok(RawRecord::default())
            }
            fn visit_str<E: de::Error>(self, _: &str) -> Result<Self::Value, E> {
                Ok(RawRecord::default())
            }
            fn visit_borrowed_str<E: de::Error>(self, _: &'de str) -> Result<Self::Value, E> {
                Ok(RawRecord::default())
            }
            fn visit_string<E: de::Error>(self, _: String) -> Result<Self::Value, E> {
                Ok(RawRecord::default())
            }
            fn visit_bytes<E: de::Error>(self, _: &[u8]) -> Result<Self::Value, E> {
                Ok(RawRecord::default())
            }
            fn visit_borrowed_bytes<E: de::Error>(self, _: &'de [u8]) -> Result<Self::Value, E> {
                Ok(RawRecord::default())
            }
            fn visit_byte_buf<E: de::Error>(self, _: Vec<u8>) -> Result<Self::Value, E> {
                Ok(RawRecord::default())
            }
            fn visit_none<E: de::Error>(self) -> Result<Self::Value, E> {
                Ok(RawRecord::default())
            }
            fn visit_unit<E: de::Error>(self) -> Result<Self::Value, E> {
                Ok(RawRecord::default())
            }
            fn visit_some<D: Deserializer<'de>>(self, d: D) -> Result<Self::Value, D::Error> {
                let _ = IgnoredAny::deserialize(d)?;
                Ok(RawRecord::default())
            }
            fn visit_seq<A: SeqAccess<'de>>(self, mut seq: A) -> Result<Self::Value, A::Error> {
                while seq.next_element::<IgnoredAny>()?.is_some() {}
                Ok(RawRecord::default())
            }

            fn visit_map<M: MapAccess<'de>>(self, mut map: M) -> Result<Self::Value, M::Error> {
                let mut rec = RawRecord::default();
                while let Some(k) = map.next_key::<CowStr<'de>>()? {
                    match k.0.as_ref() {
                        "recv_t" => rec.recv_t = Some(map.next_value::<&'de RawValue>()?),
                        "recv_utc" => rec.recv_utc = Some(map.next_value::<&'de RawValue>()?),
                        "msg" => rec.msg = map.next_value::<RawMsg<'de>>()?,
                        _ => {
                            let _ = map.next_value::<IgnoredAny>()?;
                        }
                    }
                }
                Ok(rec)
            }
        }
        deserializer.deserialize_any(RawRecordVisitor)
    }
}
