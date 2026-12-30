use std::collections::BTreeMap;
use std::fs::File;
use std::io::{BufRead, BufReader};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

use anyhow::{Context, Result};
use serde::{Deserialize, Serialize};
use tokio::io::{AsyncBufReadExt, AsyncWriteExt, BufReader as TokioBufReader};
use tokio::net::{UnixListener, UnixStream};
use tokio::sync::watch;

use crate::broker::BrokerPermitClient;
use crate::clock::{mono_raw_ns, wall_ts};
use crate::drops::{DropsEnvelope, DEFAULT_DROP_BATCH_SIZE};
use crate::framing::{read_frame, write_json_frame};
use crate::ipc::{IpcServers, LanePaths};
use crate::pipeline::{IntakeConfig, IntakePipeline};

#[derive(Debug, Deserialize)]
struct ReplayLine {
    at_ms: f64,
    frame: String,
}

#[derive(Debug, Serialize)]
pub struct PercentilesMs {
    pub count: usize,
    pub p50: f64,
    pub p95: f64,
    pub p99: f64,
    pub max: f64,
}

#[derive(Debug, Serialize)]
pub struct ReplayMetrics {
    pub replay_file: String,
    pub frames_in: u64,
    pub rfq_created_in: u64,
    pub rfq_deleted_in: u64,
    pub quote_created_dropped: u64,
    pub enqueued: u64,
    pub dispatched_by_intake: u64,
    pub dispatched_received_by_consumer: u64,
    pub lifecycle_received_by_consumer: u64,
    pub drops_enqueued: u64,
    pub drops_emitted: u64,
    pub drops_received_by_consumer: u64,
    pub drops_overflowed: u64,
    pub drops_by_reason: BTreeMap<String, u64>,
    pub drops_by_stage: BTreeMap<String, u64>,
    pub consumer_drops_by_reason: BTreeMap<String, u64>,
    pub stage1_ms: PercentilesMs,
    pub queue_wait_dispatched_ms: PercentilesMs,
    pub peak_queue_depth: usize,
    pub peak_rss_kb: Option<u64>,
    pub peak_rss_mb: Option<f64>,
    pub broker_permits_granted: u64,
    pub broker_permits_denied: u64,
    pub fake_broker_requests: Vec<serde_json::Value>,
    pub replay_duration_s: f64,
    pub credit_rate_per_s: Option<f64>,
}

fn compute_percentiles_ms(samples_ns: &[u64]) -> PercentilesMs {
    if samples_ns.is_empty() {
        return PercentilesMs {
            count: 0,
            p50: 0.0,
            p95: 0.0,
            p99: 0.0,
            max: 0.0,
        };
    }
    let mut sorted = samples_ns.to_vec();
    sorted.sort_unstable();
    let pick = |pct: f64| -> f64 {
        let idx = ((sorted.len() - 1) as f64 * pct).round() as usize;
        sorted[idx.min(sorted.len() - 1)] as f64 / 1e6
    };
    PercentilesMs {
        count: sorted.len(),
        p50: pick(0.50),
        p95: pick(0.95),
        p99: pick(0.99),
        max: *sorted.last().unwrap() as f64 / 1e6,
    }
}

fn read_vm_hwm_kb() -> Option<u64> {
    let text = std::fs::read_to_string("/proc/self/status").ok()?;
    for line in text.lines() {
        if let Some(rest) = line.strip_prefix("VmHWM:") {
            return rest.split_whitespace().next()?.parse::<u64>().ok();
        }
    }
    None
}

async fn start_fake_broker(
    sock_path: PathBuf,
    recorded: Arc<Mutex<Vec<serde_json::Value>>>,
    mut stop: watch::Receiver<bool>,
) -> std::io::Result<tokio::task::JoinHandle<()>> {
    if sock_path.exists() {
        let _ = std::fs::remove_file(&sock_path);
    }
    let listener = UnixListener::bind(&sock_path)?;
    let handle = tokio::spawn(async move {
        loop {
            if *stop.borrow() {
                break;
            }
            tokio::select! {
                _ = stop.changed() => break,
                accepted = listener.accept() => {
                    if let Ok((stream, _)) = accepted {
                        let (r, mut w) = stream.into_split();
                        let mut br = TokioBufReader::new(r);
                        let mut line = String::new();
                        if br.read_line(&mut line).await.unwrap_or(0) > 0 {
                            if let Ok(v) = serde_json::from_str::<serde_json::Value>(&line) {
                                recorded.lock().unwrap().push(v);
                            }
                            let _ = w.write_all(b"{\"ok\":true}\n").await;
                            let _ = w.flush().await;
                        }
                    }
                }
            }
        }
        let _ = std::fs::remove_file(&sock_path);
    });
    Ok(handle)
}

#[derive(Default)]
struct ConsumerStats {
    dispatched: AtomicU64,
    lifecycle: AtomicU64,
    drops_received: AtomicU64,
    drops_by_reason: Mutex<BTreeMap<String, u64>>,
}

async fn connect_retry(path: &Path) -> Result<UnixStream> {
    for _ in 0..50 {
        if let Ok(s) = UnixStream::connect(path).await {
            return Ok(s);
        }
        tokio::time::sleep(Duration::from_millis(10)).await;
    }
    anyhow::bail!("failed to connect to UDS lane {}", path.display())
}

pub async fn run_replay(
    replay_file: &Path,
    metrics_out: &Path,
    socket_dir: Option<&Path>,
    freshness_bound_s: f64,
    credit_rate: Option<f64>,
) -> Result<ReplayMetrics> {
    run_replay_ext(
        replay_file,
        metrics_out,
        socket_dir,
        freshness_bound_s,
        credit_rate,
        false,
        3.0,
    )
    .await
}

pub async fn run_replay_ext(
    replay_file: &Path,
    metrics_out: &Path,
    socket_dir: Option<&Path>,
    freshness_bound_s: f64,
    credit_rate: Option<f64>,
    external_consumer: bool,
    drain_timeout_s: f64,
) -> Result<ReplayMetrics> {
    let owned_tmp_dir = if socket_dir.is_none() {
        let p = std::env::current_dir()?.join(format!(
            ".s2-intake-replay-{}",
            std::process::id()
        ));
        std::fs::create_dir_all(&p)?;
        Some(p)
    } else {
        None
    };
    let sock_dir = socket_dir
        .or(owned_tmp_dir.as_deref())
        .expect("socket dir set");
    std::fs::create_dir_all(sock_dir)?;

    // Start fake broker and acquire exactly ONE permit (one connect).
    let broker_sock = sock_dir.join("fake-broker.sock");
    let broker_recorded = Arc::new(Mutex::new(Vec::new()));
    let (broker_stop_tx, broker_stop_rx) = watch::channel(false);
    let broker_task = start_fake_broker(
        broker_sock.clone(),
        Arc::clone(&broker_recorded),
        broker_stop_rx,
    )
    .await?;

    let broker_client = BrokerPermitClient::new(&broker_sock);
    let granted = broker_client.acquire_ws_connect().await;
    if !granted {
        let _ = broker_stop_tx.send(true);
        let _ = broker_task.await;
        anyhow::bail!("fake broker denied replay permit");
    }

    // Load replay file into memory before starting paced clock.
    let f = File::open(replay_file)
        .with_context(|| format!("opening replay file {}", replay_file.display()))?;
    let reader = BufReader::new(f);
    let mut events: Vec<ReplayLine> = Vec::new();
    for line in reader.lines() {
        let line = line?;
        if line.trim().is_empty() {
            continue;
        }
        let rec: ReplayLine = serde_json::from_str(&line)
            .with_context(|| "parsing replay NDJSON line")?;
        events.push(rec);
    }

    let ws_connect_ts = wall_ts();
    let mut cfg = IntakeConfig::default();
    cfg.freshness_bound_s = freshness_bound_s;
    cfg.record_latencies = true;
    let pipeline = Arc::new(Mutex::new(IntakePipeline::new(cfg, ws_connect_ts, 0.0)));

    let ipc = IpcServers::start(sock_dir, Arc::clone(&pipeline))?;
    let lane_paths = LanePaths::in_dir(sock_dir);
    let cstats = Arc::new(ConsumerStats::default());

    let (wk_stop_tx, wk_stop_rx) = watch::channel(false);
    let mut lc_task: Option<tokio::task::JoinHandle<()>> = None;
    let mut dr_task: Option<tokio::task::JoinHandle<()>> = None;
    let mut wk_task: Option<tokio::task::JoinHandle<()>> = None;

    if external_consumer {
        let connect_deadline = Instant::now() + Duration::from_secs_f64(drain_timeout_s.max(30.0));
        while !ipc.counters.all_lanes_connected() {
            if Instant::now() >= connect_deadline {
                ipc.shutdown().await;
                let _ = broker_stop_tx.send(true);
                let _ = broker_task.await;
                anyhow::bail!("timed out waiting for external consumer on all 3 UDS lanes");
            }
            let _ = tokio::time::timeout(
                Duration::from_millis(50),
                ipc.counters.connect_notify.notified(),
            )
            .await;
        }
        // Refresh connect anchor once external consumer has attached.
        pipeline
            .lock()
            .expect("pipeline mutex poisoned")
            .on_ws_connect(wall_ts(), Some(0.0));
        tokio::time::sleep(Duration::from_millis(25)).await;
    } else {
        // Connect in-process consumer on all 3 lanes.
        let lc_stream = connect_retry(&lane_paths.lifecycle).await?;
        let wk_stream = connect_retry(&lane_paths.work).await?;
        let dr_stream = connect_retry(&lane_paths.drops).await?;

        // Give server accept loops a moment to register clients before injecting frames.
        tokio::time::sleep(Duration::from_millis(25)).await;

        let lc_stats = Arc::clone(&cstats);
        lc_task = Some(tokio::spawn(async move {
            let mut r = lc_stream;
            while let Ok(Some(_)) = read_frame(&mut r).await {
                lc_stats.lifecycle.fetch_add(1, Ordering::Relaxed);
            }
        }));

        let dr_stats = Arc::clone(&cstats);
        dr_task = Some(tokio::spawn(async move {
            let mut r = dr_stream;
            while let Ok(Some(bytes)) = read_frame(&mut r).await {
                if let Ok(env) = serde_json::from_slice::<DropsEnvelope>(&bytes) {
                    let mut map = dr_stats.drops_by_reason.lock().unwrap();
                    for rec in env.drops {
                        dr_stats.drops_received.fetch_add(1, Ordering::Relaxed);
                        *map.entry(rec.reason).or_insert(0) += 1;
                    }
                }
            }
        }));

        let wk_stats = Arc::clone(&cstats);
        let wk_stop_rx_inner = wk_stop_rx.clone();
        wk_task = Some(tokio::spawn(async move {
            let (mut r, w) = wk_stream.into_split();
            let writer = Arc::new(tokio::sync::Mutex::new(w));

            if let Some(rate) = credit_rate {
                if rate > 0.0 {
                    let w_grant = Arc::clone(&writer);
                    let mut stop_grant = wk_stop_rx_inner.clone();
                    let period = Duration::from_secs_f64(1.0 / rate);
                    tokio::spawn(async move {
                        // Initial burst of 3 credits, then steady pace at `rate`/s.
                        let init = serde_json::json!({"type": "credit", "n": 3});
                        let _ = write_json_frame(&mut *w_grant.lock().await, &init).await;
                        let mut iv = tokio::time::interval(period);
                        iv.tick().await;
                        loop {
                            if *stop_grant.borrow() {
                                break;
                            }
                            tokio::select! {
                                _ = stop_grant.changed() => break,
                                _ = iv.tick() => {
                                    let msg = serde_json::json!({"type": "credit", "n": 1});
                                    if write_json_frame(&mut *w_grant.lock().await, &msg).await.is_err() {
                                        break;
                                    }
                                }
                            }
                        }
                    });
                }
                while let Ok(Some(bytes)) = read_frame(&mut r).await {
                    wk_stats.dispatched.fetch_add(1, Ordering::Relaxed);
                    let rfq_id = serde_json::from_slice::<serde_json::Value>(&bytes)
                        .ok()
                        .and_then(|v| v.get("rfq_id").and_then(|s| s.as_str()).map(str::to_owned));
                    let w_ack = Arc::clone(&writer);
                    tokio::spawn(async move {
                        tokio::time::sleep(Duration::from_millis(5)).await;
                        if let Some(rid) = rfq_id {
                            let ack = serde_json::json!({"type": "ack", "rfq_id": rid});
                            let _ = write_json_frame(&mut *w_ack.lock().await, &ack).await;
                        }
                    });
                }
            } else {
                // Default: fixed 3-credit window refilled on each dispatch ack after 5 ms simulated handling.
                let init = serde_json::json!({"type": "credit", "n": 3});
                let _ = write_json_frame(&mut *writer.lock().await, &init).await;
                while let Ok(Some(bytes)) = read_frame(&mut r).await {
                    wk_stats.dispatched.fetch_add(1, Ordering::Relaxed);
                    let rfq_id = serde_json::from_slice::<serde_json::Value>(&bytes)
                        .ok()
                        .and_then(|v| v.get("rfq_id").and_then(|s| s.as_str()).map(str::to_owned));
                    let w_ack = Arc::clone(&writer);
                    tokio::spawn(async move {
                        tokio::time::sleep(Duration::from_millis(5)).await;
                        let msg = match rfq_id {
                            Some(rid) => serde_json::json!({"type": "credit", "n": 1, "rfq_id": rid}),
                            None => serde_json::json!({"type": "credit", "n": 1}),
                        };
                        let _ = write_json_frame(&mut *w_ack.lock().await, &msg).await;
                    });
                }
            }
            let _ = wk_stop_rx_inner.borrow();
        }));
    }

    // Inject frames paced by at_ms against real wall clock (monotonic Instant).
    let start = Instant::now();
    for ev in &events {
        let target = start + Duration::from_secs_f64(ev.at_ms.max(0.0) / 1000.0);
        let now = Instant::now();
        if target > now {
            tokio::time::sleep_until(tokio::time::Instant::from_std(target)).await;
        }
        let r_ts = wall_ts();
        let r_mono = mono_raw_ns();
        let res = {
            let mut p = pipeline.lock().expect("pipeline mutex poisoned");
            p.ingest_raw(&ev.frame, r_ts, r_mono, mono_raw_ns)
        };
        if let Some(lc) = res.lifecycle {
            let _ = ipc.lifecycle_tx.try_send(lc);
        }
        if res.enqueued {
            ipc.work_notify.notify_one();
        }
        if res.drop_ring_len >= DEFAULT_DROP_BATCH_SIZE {
            ipc.drops_notify.notify_one();
        }
    }

    // Wait for in-flight dispatch credits and pop-time expiry to drain cleanly.
    let drain_deadline = Instant::now() + Duration::from_secs_f64(drain_timeout_s.max(0.1));
    while Instant::now() < drain_deadline {
        let (qlen, active_len) = {
            let p = pipeline.lock().expect("pipeline mutex poisoned");
            (p.queue.len(), p.active_count())
        };
        if qlen == 0 && (!external_consumer || active_len == 0) {
            break;
        }
        ipc.work_notify.notify_one();
        tokio::time::sleep(Duration::from_millis(10)).await;
    }
    // Let last consumer acks and scheduled drop flushes finish.
    tokio::time::sleep(Duration::from_millis(200)).await;
    let duration_s = start.elapsed().as_secs_f64();

    // Shutdown servers (flushes all remaining drops in the ring!) and await consumer tasks.
    let _ = wk_stop_tx.send(true);
    let _ = wk_stop_rx;
    let ipc_counters = Arc::clone(&ipc.counters);
    ipc.shutdown().await;
    if let Some(t) = lc_task {
        let _ = t.await;
    }
    if let Some(t) = wk_task {
        let _ = t.await;
    }
    if let Some(t) = dr_task {
        let _ = t.await;
    }

    let _ = broker_stop_tx.send(true);
    let _ = broker_task.await;

    if let Some(dir) = owned_tmp_dir {
        let _ = std::fs::remove_dir_all(dir);
    }

    let p = pipeline.lock().expect("pipeline mutex poisoned");
    let peak_rss_kb = read_vm_hwm_kb();
    let metrics = ReplayMetrics {
        replay_file: replay_file.display().to_string(),
        frames_in: p.counters.frames_in,
        rfq_created_in: p.counters.rfq_created_in,
        rfq_deleted_in: p.counters.rfq_deleted_in,
        quote_created_dropped: p.counters.quote_created_dropped,
        enqueued: p.counters.enqueued,
        dispatched_by_intake: p.counters.dispatched,
        dispatched_received_by_consumer: cstats.dispatched.load(Ordering::Relaxed),
        lifecycle_received_by_consumer: cstats.lifecycle.load(Ordering::Relaxed),
        drops_enqueued: p.drops.enqueued,
        drops_emitted: ipc_counters.drops_emitted.load(Ordering::Relaxed),
        drops_received_by_consumer: cstats.drops_received.load(Ordering::Relaxed),
        drops_overflowed: p.drops.overflowed,
        drops_by_reason: p.counters.drops_by_reason.clone(),
        drops_by_stage: p.counters.drops_by_stage.clone(),
        consumer_drops_by_reason: cstats.drops_by_reason.lock().unwrap().clone(),
        stage1_ms: compute_percentiles_ms(&p.stage1_ns),
        queue_wait_dispatched_ms: compute_percentiles_ms(&p.queue_wait_ns),
        peak_queue_depth: p.queue.peak_depth,
        peak_rss_kb,
        peak_rss_mb: peak_rss_kb.map(|kb| kb as f64 / 1024.0),
        broker_permits_granted: broker_client.granted(),
        broker_permits_denied: broker_client.denied(),
        fake_broker_requests: broker_recorded.lock().unwrap().clone(),
        replay_duration_s: duration_s,
        credit_rate_per_s: credit_rate,
    };

    if let Some(parent) = metrics_out.parent() {
        if !parent.as_os_str().is_empty() {
            std::fs::create_dir_all(parent)?;
        }
    }
    std::fs::write(metrics_out, serde_json::to_string_pretty(&metrics)?)?;
    Ok(metrics)
}
