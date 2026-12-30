use std::collections::{HashMap, HashSet, VecDeque};

pub const DEFAULT_DEDUP_CAPACITY: usize = 100_000;
const TOMBSTONE_PRUNE_THRESHOLD: usize = 100_000;
const TOMBSTONE_MAX_AGE_S: f64 = 3600.0;

/// Bounded claim-once ring set for `rfq_id` deduplication.
/// First sight claims the id (`true`); re-delivery before ring eviction returns `false`.
pub struct ClaimOnceSet {
    cap: usize,
    set: HashSet<String>,
    ring: VecDeque<String>,
}

impl ClaimOnceSet {
    pub fn new(cap: usize) -> Self {
        let cap = cap.max(1);
        Self {
            cap,
            set: HashSet::with_capacity(cap.min(16_384)),
            ring: VecDeque::with_capacity(cap.min(16_384)),
        }
    }

    /// Returns `true` if newly claimed, `false` if already present (duplicate).
    pub fn claim(&mut self, rfq_id: &str) -> bool {
        if self.set.contains(rfq_id) {
            return false;
        }
        if self.set.len() >= self.cap {
            if let Some(oldest) = self.ring.pop_front() {
                self.set.remove(&oldest);
            }
        }
        let owned = rfq_id.to_owned();
        self.set.insert(owned.clone());
        self.ring.push_back(owned);
        true
    }

    pub fn len(&self) -> usize {
        self.set.len()
    }

    pub fn is_empty(&self) -> bool {
        self.set.is_empty()
    }
}

/// Tombstone set for `rfq_deleted` ids (mirrors `admission.py` semantics with pruning).
pub struct TombstoneSet {
    entries: HashMap<String, f64>,
}

impl Default for TombstoneSet {
    fn default() -> Self {
        Self::new()
    }
}

impl TombstoneSet {
    pub fn new() -> Self {
        Self {
            entries: HashMap::new(),
        }
    }

    pub fn insert(&mut self, rfq_id: &str, now_ts: f64) {
        if rfq_id.is_empty() {
            return;
        }
        self.entries.insert(rfq_id.to_owned(), now_ts);
        if self.entries.len() > TOMBSTONE_PRUNE_THRESHOLD {
            let cutoff = now_ts - TOMBSTONE_MAX_AGE_S;
            self.entries.retain(|_, &mut ts| ts >= cutoff);
        }
    }

    pub fn contains(&self, rfq_id: &str) -> bool {
        self.entries.contains_key(rfq_id)
    }

    pub fn len(&self) -> usize {
        self.entries.len()
    }

    pub fn is_empty(&self) -> bool {
        self.entries.is_empty()
    }
}
