use std::collections::VecDeque;

use serde::{Deserialize, Serialize};

pub const DEFAULT_DROPS_RING_CAP: usize = 65_536;
pub const DEFAULT_DROP_BATCH_SIZE: usize = 64;
pub const DEFAULT_DROP_FLUSH_MS: u64 = 100;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DropRecord {
    pub rfq_id: String,
    pub receipt_ts: f64,
    pub created_ts: Option<f64>,
    pub reason: String,
    pub venue_age_s: f64,
    pub queue_wait_s: f64,
    pub drop_stage: String,
    pub basis: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DropsEnvelope {
    #[serde(rename = "type")]
    pub env_type: String,
    pub drops: Vec<DropRecord>,
}

/// Bounded in-memory ring of drop records drained asynchronously onto `drops.sock`.
/// Never blocks the WebSocket reader; overflows are counted in metrics.
pub struct DropsRing {
    cap: usize,
    buf: VecDeque<DropRecord>,
    pub enqueued: u64,
    pub overflowed: u64,
    pub drained: u64,
}

impl DropsRing {
    pub fn new(cap: usize) -> Self {
        let cap = cap.max(1);
        Self {
            cap,
            buf: VecDeque::with_capacity(cap.min(4096)),
            enqueued: 0,
            overflowed: 0,
            drained: 0,
        }
    }

    /// Push one drop record without blocking. Returns `false` if dropped due to ring overflow.
    pub fn push(&mut self, rec: DropRecord) -> bool {
        if self.buf.len() >= self.cap {
            self.overflowed += 1;
            return false;
        }
        self.buf.push_back(rec);
        self.enqueued += 1;
        true
    }

    /// Drain up to `max_items` records into a batch.
    pub fn drain_batch(&mut self, max_items: usize) -> Vec<DropRecord> {
        let n = self.buf.len().min(max_items);
        let mut out = Vec::with_capacity(n);
        for _ in 0..n {
            if let Some(rec) = self.buf.pop_front() {
                out.push(rec);
            }
        }
        self.drained += out.len() as u64;
        out
    }

    pub fn len(&self) -> usize {
        self.buf.len()
    }

    pub fn is_empty(&self) -> bool {
        self.buf.is_empty()
    }
}
