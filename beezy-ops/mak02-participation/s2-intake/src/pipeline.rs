use std::collections::{BTreeMap, HashSet, VecDeque};

use serde::{Deserialize, Serialize};
use serde_json::value::RawValue;
use serde_json::Value;

use crate::clock::parse_venue_created_ts;
use crate::dedup::{ClaimOnceSet, TombstoneSet, DEFAULT_DEDUP_CAPACITY};
use crate::drops::{DropRecord, DropsRing, DEFAULT_DROPS_RING_CAP};
use crate::queue::{BoundedNewestQueue, QueueEntry, DEFAULT_MAX_QUEUE_DEPTH};
use crate::screens::{
    extract_rfq_id, screen_rfq_stateless, REASON_DUPLICATE_AT_INTAKE, REASON_NOT_NBA,
    REASON_RFQ_DELETED_EVICTED, REASON_STALE_AT_INTAKE, REASON_UNPARSED_AT_INTAKE,
};

pub const DEFAULT_FRESHNESS_BOUND_S: f64 = 15.0;
pub const DEFAULT_POP_MAX_QUEUE_WAIT_S: f64 = 1.0;
const ACTIVE_DISPATCHED_CAP: usize = 16_384;

#[derive(Debug, Clone)]
pub struct IntakeConfig {
    pub freshness_bound_s: f64,
    pub pop_max_queue_wait_s: f64,
    pub queue_cap: usize,
    pub dedup_cap: usize,
    pub drops_ring_cap: usize,
    pub record_latencies: bool,
}

impl Default for IntakeConfig {
    fn default() -> Self {
        Self {
            freshness_bound_s: DEFAULT_FRESHNESS_BOUND_S,
            pop_max_queue_wait_s: DEFAULT_POP_MAX_QUEUE_WAIT_S,
            queue_cap: DEFAULT_MAX_QUEUE_DEPTH,
            dedup_cap: DEFAULT_DEDUP_CAPACITY,
            drops_ring_cap: DEFAULT_DROPS_RING_CAP,
            record_latencies: false,
        }
    }
}

#[derive(Debug, Serialize)]
pub struct DispatchEnvelope {
    #[serde(rename = "type")]
    pub env_type: &'static str,
    pub rfq_id: String,
    pub receipt_ts: f64,
    pub created_ts: Option<f64>,
    /// WS receive stamp (Neon ruling Stage 1 start, `t_ws_recv`).
    pub recv_mono_ns: u64,
    /// Screening-completion stamp (Stage 1 end / Stage 2 start).
    pub screened_mono_ns: u64,
    /// Dispatch (pop + work.sock send) stamp (Stage 2 end / Stage 3 start).
    pub dispatched_mono_ns: u64,
    pub is_connect_snapshot: bool,
    pub msg: Box<RawValue>,
}

#[derive(Debug, Serialize)]
pub struct LifecycleEnvelope {
    #[serde(rename = "type")]
    pub env_type: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub rfq_id: Option<String>,
    pub receipt_ts: f64,
    pub recv_mono_ns: u64,
    pub msg: Box<RawValue>,
}

#[derive(Debug, Default)]
pub struct IngestResult {
    pub enqueued: bool,
    pub lifecycle: Option<LifecycleEnvelope>,
    pub drop_ring_len: usize,
}

#[derive(Debug, Default, Clone, Serialize)]
pub struct PipelineCounters {
    pub frames_in: u64,
    pub rfq_created_in: u64,
    pub rfq_deleted_in: u64,
    pub quote_created_dropped: u64,
    pub quote_accepted_forwarded: u64,
    pub quote_executed_forwarded: u64,
    pub rfq_deleted_forwarded: u64,
    pub other_events_ignored: u64,
    pub unparsed_count_only: u64,
    pub enqueued: u64,
    pub dispatched: u64,
    /// WS connections established (initial connect + every reconnect).
    pub ws_connects: u64,
    /// Reconnects forced by the inactivity bound (see `ws::WS_INACTIVITY_BOUND_S`).
    pub inactivity_reconnects: u64,
    /// Reconnects after a venue close / stream error surfaced on the read side.
    pub stream_end_reconnects: u64,
    pub drops_by_reason: BTreeMap<String, u64>,
    pub drops_by_stage: BTreeMap<String, u64>,
    pub server_date_header_absent: u64,
}

#[derive(Deserialize)]
struct RawWsFrame<'a> {
    #[serde(rename = "type")]
    event_type: Option<&'a str>,
    #[serde(borrow)]
    msg: Option<&'a RawValue>,
}

/// Pure, synchronous state machine implementing the s2-intake pipeline.
pub struct IntakePipeline {
    pub cfg: IntakeConfig,
    pub ws_connect_ts: f64,
    pub server_offset_s: f64,
    dedup: ClaimOnceSet,
    deleted: TombstoneSet,
    active_dispatched: HashSet<String>,
    active_order: VecDeque<String>,
    pub queue: BoundedNewestQueue,
    pub drops: DropsRing,
    pub counters: PipelineCounters,
    pub stage1_ns: Vec<u64>,
    pub queue_wait_ns: Vec<u64>,
    /// Stage 2 waits for live-class (non-connect-snapshot) dispatches only;
    /// this is the class the ruling's 350 ms Stage 2 budget binds.
    pub queue_wait_live_ns: Vec<u64>,
    last_enqueued_id: Option<String>,
}

impl IntakePipeline {
    pub fn new(cfg: IntakeConfig, ws_connect_ts: f64, server_offset_s: f64) -> Self {
        let dedup = ClaimOnceSet::new(cfg.dedup_cap);
        let queue = BoundedNewestQueue::new(cfg.queue_cap);
        let drops = DropsRing::new(cfg.drops_ring_cap);
        Self {
            cfg,
            ws_connect_ts,
            server_offset_s,
            dedup,
            deleted: TombstoneSet::new(),
            active_dispatched: HashSet::new(),
            active_order: VecDeque::new(),
            queue,
            drops,
            counters: PipelineCounters::default(),
            stage1_ns: Vec::new(),
            queue_wait_ns: Vec::new(),
            queue_wait_live_ns: Vec::new(),
            last_enqueued_id: None,
        }
    }

    /// Update connection anchor and server offset on each WS connect/reconnect.
    pub fn on_ws_connect(&mut self, ws_connect_ts: f64, server_offset_s: Option<f64>) {
        self.counters.ws_connects += 1;
        self.ws_connect_ts = ws_connect_ts;
        match server_offset_s {
            Some(off) if off.is_finite() => self.server_offset_s = off,
            _ => {
                self.server_offset_s = 0.0;
                self.counters.server_date_header_absent += 1;
            }
        }
    }

    /// Record a reconnect forced by the inactivity bound (ws loop).
    pub fn note_inactivity_reconnect(&mut self) {
        self.counters.inactivity_reconnects += 1;
    }

    /// Record a reconnect after the read side of the stream ended
    /// (venue close frame, transport error, or stream end).
    pub fn note_stream_end_reconnect(&mut self) {
        self.counters.stream_end_reconnects += 1;
    }

    /// Latency + counter snapshot in the same JSON shape replay mode writes
    /// (`stage1_ms`, `queue_wait_dispatched_ms`, `queue_wait_live_ms`), so
    /// live mode emits the ruling's Stage 1 / Stage 2 surfaces too.
    pub fn latency_metrics_json(&self) -> serde_json::Value {
        fn pct(samples_ns: &[u64]) -> serde_json::Value {
            if samples_ns.is_empty() {
                return serde_json::json!({"count": 0, "p50": 0.0, "p95": 0.0, "p99": 0.0, "max": 0.0});
            }
            let mut sorted = samples_ns.to_vec();
            sorted.sort_unstable();
            let pick = |p: f64| -> f64 {
                let idx = ((sorted.len() - 1) as f64 * p).round() as usize;
                sorted[idx.min(sorted.len() - 1)] as f64 / 1e6
            };
            serde_json::json!({
                "count": sorted.len(),
                "p50": pick(0.50),
                "p95": pick(0.95),
                "p99": pick(0.99),
                "max": *sorted.last().unwrap() as f64 / 1e6,
            })
        }
        serde_json::json!({
            "frames_in": self.counters.frames_in,
            "rfq_created_in": self.counters.rfq_created_in,
            "enqueued": self.counters.enqueued,
            "dispatched": self.counters.dispatched,
            "ws_connects": self.counters.ws_connects,
            "inactivity_reconnects": self.counters.inactivity_reconnects,
            "stream_end_reconnects": self.counters.stream_end_reconnects,
            "drops_by_reason": self.counters.drops_by_reason,
            "stage1_ms": pct(&self.stage1_ns),
            "queue_wait_dispatched_ms": pct(&self.queue_wait_ns),
            "queue_wait_live_ms": pct(&self.queue_wait_live_ns),
        })
    }

    /// Mark an active dispatched RFQ as completed/decided (safe to call if absent).
    pub fn release_active(&mut self, rfq_id: &str) {
        self.active_dispatched.remove(rfq_id);
    }

    /// Number of currently dispatched-but-not-yet-released RFQs.
    pub fn active_count(&self) -> usize {
        self.active_dispatched.len()
    }

    fn track_active(&mut self, rfq_id: &str) {
        if self.active_dispatched.insert(rfq_id.to_owned()) {
            self.active_order.push_back(rfq_id.to_owned());
            while self.active_dispatched.len() > ACTIVE_DISPATCHED_CAP {
                if let Some(old) = self.active_order.pop_front() {
                    self.active_dispatched.remove(&old);
                } else {
                    break;
                }
            }
        }
    }

    fn emit_drop(
        &mut self,
        rfq_id: String,
        receipt_ts: f64,
        created_ts: Option<f64>,
        reason: &str,
        venue_age_s: f64,
        queue_wait_s: f64,
        drop_stage: &str,
        basis: &str,
    ) {
        *self
            .counters
            .drops_by_reason
            .entry(reason.to_owned())
            .or_insert(0) += 1;
        *self
            .counters
            .drops_by_stage
            .entry(drop_stage.to_owned())
            .or_insert(0) += 1;
        self.drops.push(DropRecord {
            rfq_id,
            receipt_ts,
            created_ts,
            reason: reason.to_owned(),
            venue_age_s,
            queue_wait_s,
            drop_stage: drop_stage.to_owned(),
            basis: basis.to_owned(),
        });
    }

    #[inline]
    fn compute_age(&self, now_wall: f64, receipt_ts: f64, created_ts: Option<f64>) -> (f64, &'static str) {
        match created_ts {
            Some(cts) => ((now_wall + self.server_offset_s) - cts, "venue_created_ts"),
            None => (now_wall - receipt_ts, "receipt_fallback"),
        }
    }

    /// Process one raw Kalshi WS frame JSON string.
    /// Accepts explicit timestamps so tests are fully deterministic.
    pub fn ingest_raw(&mut self, raw: &str, receipt_ts: f64, recv_mono_ns: u64, screened_mono_fn: impl FnOnce() -> u64) -> IngestResult {
        self.counters.frames_in += 1;
        let mut out = IngestResult::default();

        let parsed_frame: RawWsFrame<'_> = match serde_json::from_str(raw) {
            Ok(f) => f,
            Err(_) => {
                self.counters.unparsed_count_only += 1;
                *self
                    .counters
                    .drops_by_reason
                    .entry(REASON_UNPARSED_AT_INTAKE.to_owned())
                    .or_insert(0) += 1;
                out.drop_ring_len = self.drops.len();
                return out;
            }
        };

        let Some(event_type) = parsed_frame.event_type else {
            self.counters.other_events_ignored += 1;
            out.drop_ring_len = self.drops.len();
            return out;
        };

        match event_type {
            "rfq_created" => {
                self.counters.rfq_created_in += 1;
                let Some(raw_msg) = parsed_frame.msg else {
                    self.counters.unparsed_count_only += 1;
                    *self
                        .counters
                        .drops_by_reason
                        .entry(REASON_UNPARSED_AT_INTAKE.to_owned())
                        .or_insert(0) += 1;
                    out.drop_ring_len = self.drops.len();
                    return out;
                };
                self.handle_rfq_created(raw_msg, receipt_ts, recv_mono_ns, &mut out);
                // Screening is complete the instant handle_rfq_created returns:
                // stamp Stage 1 (t_screened - t_ws_recv) and, if the RFQ was
                // enqueued, stamp the queue entry so Stage 2 measures
                // t_dispatched - t_screened per the ruling.
                let t_screened = screened_mono_fn();
                if let Some(id) = self.last_enqueued_id.take() {
                    self.queue.set_screened_mono_ns(&id, t_screened);
                }
                if self.cfg.record_latencies {
                    self.stage1_ns.push(t_screened.saturating_sub(recv_mono_ns));
                }
            }
            "rfq_deleted" => {
                self.counters.rfq_deleted_in += 1;
                if let Some(raw_msg) = parsed_frame.msg {
                    self.handle_rfq_deleted(raw_msg, receipt_ts, recv_mono_ns, &mut out);
                }
            }
            "quote_created" => {
                self.counters.quote_created_dropped += 1;
            }
            "quote_accepted" => {
                self.counters.quote_accepted_forwarded += 1;
                let raw_msg = parsed_frame
                    .msg
                    .map(|r| r.to_owned())
                    .unwrap_or_else(|| RawValue::from_string("{}".to_owned()).unwrap());
                let rfq_id = serde_json::from_str::<Value>(raw_msg.get())
                    .ok()
                    .and_then(|v| extract_rfq_id(&v));
                out.lifecycle = Some(LifecycleEnvelope {
                    env_type: "quote_accepted".to_owned(),
                    rfq_id,
                    receipt_ts,
                    recv_mono_ns,
                    msg: raw_msg,
                });
            }
            "quote_executed" => {
                self.counters.quote_executed_forwarded += 1;
                let raw_msg = parsed_frame
                    .msg
                    .map(|r| r.to_owned())
                    .unwrap_or_else(|| RawValue::from_string("{}".to_owned()).unwrap());
                let rfq_id = serde_json::from_str::<Value>(raw_msg.get())
                    .ok()
                    .and_then(|v| extract_rfq_id(&v));
                out.lifecycle = Some(LifecycleEnvelope {
                    env_type: "quote_executed".to_owned(),
                    rfq_id,
                    receipt_ts,
                    recv_mono_ns,
                    msg: raw_msg,
                });
            }
            _ => {
                self.counters.other_events_ignored += 1;
            }
        }

        out.drop_ring_len = self.drops.len();
        out
    }

    fn handle_rfq_created(
        &mut self,
        raw_msg: &RawValue,
        receipt_ts: f64,
        recv_mono_ns: u64,
        out: &mut IngestResult,
    ) {
        // 1. Parse msg object and extract rfq_id.
        let msg_val: Value = match serde_json::from_str::<Value>(raw_msg.get()) {
            Ok(v) if v.is_object() => v,
            _ => {
                self.counters.unparsed_count_only += 1;
                *self
                    .counters
                    .drops_by_reason
                    .entry(REASON_UNPARSED_AT_INTAKE.to_owned())
                    .or_insert(0) += 1;
                return;
            }
        };

        let Some(rfq_id) = extract_rfq_id(&msg_val) else {
            self.counters.unparsed_count_only += 1;
            *self
                .counters
                .drops_by_reason
                .entry(REASON_UNPARSED_AT_INTAKE.to_owned())
                .or_insert(0) += 1;
            return;
        };

        let created_ts = parse_venue_created_ts(&msg_val);
        let (venue_age_s, basis) = self.compute_age(receipt_ts, receipt_ts, created_ts);

        // 2. Claim-once dedup (100k ring).
        if !self.dedup.claim(&rfq_id) {
            self.emit_drop(
                rfq_id,
                receipt_ts,
                created_ts,
                REASON_DUPLICATE_AT_INTAKE,
                venue_age_s,
                0.0,
                "intake",
                basis,
            );
            return;
        }

        // 3. Deleted tombstone check.
        if self.deleted.contains(&rfq_id) {
            self.emit_drop(
                rfq_id,
                receipt_ts,
                created_ts,
                REASON_RFQ_DELETED_EVICTED,
                venue_age_s,
                0.0,
                "intake",
                basis,
            );
            return;
        }

        // 4. Freshness at intake (offset-corrected venue age > bound).
        if venue_age_s > self.cfg.freshness_bound_s {
            self.emit_drop(
                rfq_id,
                receipt_ts,
                created_ts,
                REASON_STALE_AT_INTAKE,
                venue_age_s,
                0.0,
                "intake",
                basis,
            );
            return;
        }

        // 5. Stateless screens (exact RUST set from SCREENS.md).
        if let Err(reason) = screen_rfq_stateless(&msg_val) {
            debug_assert!(reason == REASON_UNPARSED_AT_INTAKE || reason == REASON_NOT_NBA);
            self.emit_drop(
                rfq_id,
                receipt_ts,
                created_ts,
                reason,
                venue_age_s,
                0.0,
                "intake",
                basis,
            );
            return;
        }

        // 6. Enqueue into bounded newest-first queue.
        let is_connect_snapshot = created_ts
            .map(|cts| cts < self.ws_connect_ts)
            .unwrap_or(false);

        let entry = QueueEntry {
            rfq_id: rfq_id.clone(),
            receipt_ts,
            created_ts,
            recv_mono_ns,
            screened_mono_ns: 0,
            is_connect_snapshot,
            raw_msg: raw_msg.to_owned(),
        };
        self.last_enqueued_id = Some(rfq_id);

        if let Some(evicted) = self.queue.push(entry) {
            let (ev_age, ev_basis) = self.compute_age(receipt_ts, evicted.receipt_ts, evicted.created_ts);
            let ev_wait = (recv_mono_ns.saturating_sub(evicted.recv_mono_ns)) as f64 / 1e9;
            self.emit_drop(
                evicted.rfq_id,
                evicted.receipt_ts,
                evicted.created_ts,
                REASON_STALE_AT_INTAKE,
                ev_age,
                ev_wait,
                "queue",
                ev_basis,
            );
        }

        self.counters.enqueued += 1;
        out.enqueued = true;
    }

    fn handle_rfq_deleted(
        &mut self,
        raw_msg: &RawValue,
        receipt_ts: f64,
        recv_mono_ns: u64,
        out: &mut IngestResult,
    ) {
        let msg_val: Value = match serde_json::from_str::<Value>(raw_msg.get()) {
            Ok(v) if v.is_object() => v,
            _ => return,
        };
        let Some(rfq_id) = extract_rfq_id(&msg_val) else {
            return;
        };

        // Always tombstone (even for unknown ids — v2 parity).
        self.deleted.insert(&rfq_id, receipt_ts);

        if let Some(evicted) = self.queue.remove_by_id(&rfq_id) {
            let (ev_age, ev_basis) =
                self.compute_age(receipt_ts, evicted.receipt_ts, evicted.created_ts);
            let ev_wait = (recv_mono_ns.saturating_sub(evicted.recv_mono_ns)) as f64 / 1e9;
            self.emit_drop(
                evicted.rfq_id,
                evicted.receipt_ts,
                evicted.created_ts,
                REASON_RFQ_DELETED_EVICTED,
                ev_age,
                ev_wait,
                "queue",
                ev_basis,
            );
        }

        if self.active_dispatched.contains(&rfq_id) {
            self.counters.rfq_deleted_forwarded += 1;
            out.lifecycle = Some(LifecycleEnvelope {
                env_type: "rfq_deleted".to_owned(),
                rfq_id: Some(rfq_id),
                receipt_ts,
                recv_mono_ns,
                msg: raw_msg.to_owned(),
            });
        }
    }

    /// Pop the newest surviving RFQ eligible for dispatch.
    /// Re-checks tombstone, venue age <= bound, and queue wait <= 1.0 s.
    /// Failed entries emit drop records and do NOT consume a dispatch credit.
    pub fn pop_for_dispatch(&mut self, now_wall: f64, now_mono_ns: u64) -> Option<DispatchEnvelope> {
        while let Some(entry) = self.queue.pop_newest() {
            let wait_ns = now_mono_ns.saturating_sub(entry.recv_mono_ns);
            let queue_wait_s = wait_ns as f64 / 1e9;
            let (venue_age_s, basis) =
                self.compute_age(now_wall, entry.receipt_ts, entry.created_ts);

            if self.deleted.contains(&entry.rfq_id) {
                self.emit_drop(
                    entry.rfq_id,
                    entry.receipt_ts,
                    entry.created_ts,
                    REASON_RFQ_DELETED_EVICTED,
                    venue_age_s,
                    queue_wait_s,
                    "pop",
                    basis,
                );
                continue;
            }

            if venue_age_s > self.cfg.freshness_bound_s
                || queue_wait_s > self.cfg.pop_max_queue_wait_s
            {
                self.emit_drop(
                    entry.rfq_id,
                    entry.receipt_ts,
                    entry.created_ts,
                    REASON_STALE_AT_INTAKE,
                    venue_age_s,
                    queue_wait_s,
                    "pop",
                    basis,
                );
                continue;
            }

            self.track_active(&entry.rfq_id);
            self.counters.dispatched += 1;
            if self.cfg.record_latencies {
                // Stage 2 per the ruling is t_dispatched - t_screened, NOT
                // t_dispatched - t_ws_recv (that sum charges Stage 1's screen
                // time to the queue). Fall back to the recv-based wait only
                // for entries that never got a screened stamp.
                let stage2_ns = if entry.screened_mono_ns > 0 {
                    now_mono_ns.saturating_sub(entry.screened_mono_ns)
                } else {
                    wait_ns
                };
                self.queue_wait_ns.push(stage2_ns);
                if !entry.is_connect_snapshot {
                    self.queue_wait_live_ns.push(stage2_ns);
                }
            }
            return Some(DispatchEnvelope {
                env_type: "rfq",
                rfq_id: entry.rfq_id,
                receipt_ts: entry.receipt_ts,
                created_ts: entry.created_ts,
                recv_mono_ns: entry.recv_mono_ns,
                screened_mono_ns: entry.screened_mono_ns,
                dispatched_mono_ns: now_mono_ns,
                is_connect_snapshot: entry.is_connect_snapshot,
                msg: entry.raw_msg,
            });
        }
        None
    }
}
