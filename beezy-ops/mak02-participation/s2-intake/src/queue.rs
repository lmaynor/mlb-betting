use std::cmp::Ordering;
use std::collections::{BTreeMap, HashMap};

use serde_json::value::RawValue;

pub const DEFAULT_MAX_QUEUE_DEPTH: usize = 512;

/// Priority tier: Live (`created_ts >= ws_connect_ts`) strictly preempts Snapshot (`created_ts < ws_connect_ts`).
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
pub enum PriorityTier {
    Snapshot = 0,
    Live = 1,
}

/// Total-ordering wrapper for finite `f64` keys.
#[derive(Debug, Clone, Copy)]
pub struct OrdF64(pub f64);

impl PartialEq for OrdF64 {
    fn eq(&self, other: &Self) -> bool {
        self.0.total_cmp(&other.0) == Ordering::Equal
    }
}

impl Eq for OrdF64 {}

impl PartialOrd for OrdF64 {
    fn partial_cmp(&self, other: &Self) -> Option<Ordering> {
        Some(self.cmp(other))
    }
}

impl Ord for OrdF64 {
    fn cmp(&self, other: &Self) -> Ordering {
        self.0.total_cmp(&other.0)
    }
}

#[derive(Debug, Clone, PartialEq, Eq, PartialOrd, Ord)]
pub struct QueueKey {
    pub tier: PriorityTier,
    pub created_sort_ts: OrdF64,
    pub rfq_id: String,
}

#[derive(Debug)]
pub struct QueueEntry {
    pub rfq_id: String,
    pub receipt_ts: f64,
    pub created_ts: Option<f64>,
    pub recv_mono_ns: u64,
    /// Monotonic stamp taken the instant intake screening completed for this
    /// RFQ (Neon ruling Stage 1 end / Stage 2 start). 0 until stamped.
    pub screened_mono_ns: u64,
    pub is_connect_snapshot: bool,
    pub raw_msg: Box<RawValue>,
}

/// Bounded newest-first priority queue with O(log N) removal by `rfq_id` via secondary index.
///
/// Key ordering: `(PriorityTier, created_ts, rfq_id)`.
/// - `pop_newest()` pops from the MAX end (Live before Snapshot; newest `created_ts` first).
/// - On saturation (`len > cap`), evicts from the MIN end (Snapshot before Live; oldest `created_ts` first).
pub struct BoundedNewestQueue {
    cap: usize,
    map: BTreeMap<QueueKey, QueueEntry>,
    index: HashMap<String, QueueKey>,
    pub peak_depth: usize,
}

impl BoundedNewestQueue {
    pub fn new(cap: usize) -> Self {
        let cap = cap.max(1);
        Self {
            cap,
            map: BTreeMap::new(),
            index: HashMap::with_capacity(cap.min(1024)),
            peak_depth: 0,
        }
    }

    /// Insert an entry. If capacity is exceeded, evicts and returns the oldest entry.
    pub fn push(&mut self, entry: QueueEntry) -> Option<QueueEntry> {
        let tier = if entry.is_connect_snapshot {
            PriorityTier::Snapshot
        } else {
            PriorityTier::Live
        };
        let sort_ts = entry.created_ts.unwrap_or(entry.receipt_ts);
        let key = QueueKey {
            tier,
            created_sort_ts: OrdF64(sort_ts),
            rfq_id: entry.rfq_id.clone(),
        };
        // If an id somehow already exists, replace it cleanly.
        if let Some(old_key) = self.index.insert(entry.rfq_id.clone(), key.clone()) {
            self.map.remove(&old_key);
        }
        self.map.insert(key, entry);

        let evicted = if self.map.len() > self.cap {
            self.map.pop_first().map(|(_, e)| {
                self.index.remove(&e.rfq_id);
                e
            })
        } else {
            None
        };

        if self.map.len() > self.peak_depth {
            self.peak_depth = self.map.len();
        }
        evicted
    }

    /// Pop the newest entry (Live before Snapshot, max `created_ts`).
    pub fn pop_newest(&mut self) -> Option<QueueEntry> {
        self.map.pop_last().map(|(_, e)| {
            self.index.remove(&e.rfq_id);
            e
        })
    }

    /// Stamp the screening-completion time on a queued entry (Stage 1 end).
    pub fn set_screened_mono_ns(&mut self, rfq_id: &str, screened_mono_ns: u64) {
        if let Some(key) = self.index.get(rfq_id).cloned() {
            if let Some(entry) = self.map.get_mut(&key) {
                entry.screened_mono_ns = screened_mono_ns;
            }
        }
    }

    /// Evict a queued entry by `rfq_id`.
    pub fn remove_by_id(&mut self, rfq_id: &str) -> Option<QueueEntry> {
        let key = self.index.remove(rfq_id)?;
        self.map.remove(&key)
    }

    pub fn len(&self) -> usize {
        self.map.len()
    }

    pub fn is_empty(&self) -> bool {
        self.map.is_empty()
    }

    pub fn contains(&self, rfq_id: &str) -> bool {
        self.index.contains_key(rfq_id)
    }
}
