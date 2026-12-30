use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::sync::{Arc, Mutex};
use std::time::Duration;

use serde::Deserialize;
use tokio::net::{UnixListener, UnixStream};
use tokio::sync::{mpsc, watch, Notify};
use tokio::task::JoinHandle;

use crate::clock::{mono_raw_ns, wall_ts};
use crate::drops::{DropsEnvelope, DEFAULT_DROP_BATCH_SIZE, DEFAULT_DROP_FLUSH_MS};
use crate::framing::{read_frame, write_json_frame};
use crate::pipeline::{IntakePipeline, LifecycleEnvelope};

pub const LIFECYCLE_SOCK_NAME: &str = "lifecycle.sock";
pub const WORK_SOCK_NAME: &str = "work.sock";
pub const DROPS_SOCK_NAME: &str = "drops.sock";

#[derive(Debug, Deserialize)]
struct WorkControlMsg {
    #[serde(rename = "type")]
    msg_type: String,
    #[serde(default)]
    n: u64,
    #[serde(default)]
    rfq_id: Option<String>,
    #[serde(default)]
    done_rfq_id: Option<String>,
}

pub struct LanePaths {
    pub lifecycle: PathBuf,
    pub work: PathBuf,
    pub drops: PathBuf,
}

impl LanePaths {
    pub fn in_dir(dir: &Path) -> Self {
        Self {
            lifecycle: dir.join(LIFECYCLE_SOCK_NAME),
            work: dir.join(WORK_SOCK_NAME),
            drops: dir.join(DROPS_SOCK_NAME),
        }
    }
}

fn bind_unix_listener(path: &Path) -> std::io::Result<UnixListener> {
    if let Some(parent) = path.parent() {
        std::fs::create_dir_all(parent)?;
    }
    if path.exists() {
        let _ = std::fs::remove_file(path);
    }
    UnixListener::bind(path)
}

pub struct SharedCounters {
    pub drops_emitted: AtomicU64,
    pub lifecycle_emitted: AtomicU64,
    pub work_dispatched: AtomicU64,
    pub lifecycle_connected: AtomicBool,
    pub work_connected: AtomicBool,
    pub drops_connected: AtomicBool,
    pub connect_notify: Notify,
}

impl Default for SharedCounters {
    fn default() -> Self {
        Self {
            drops_emitted: AtomicU64::new(0),
            lifecycle_emitted: AtomicU64::new(0),
            work_dispatched: AtomicU64::new(0),
            lifecycle_connected: AtomicBool::new(false),
            work_connected: AtomicBool::new(false),
            drops_connected: AtomicBool::new(false),
            connect_notify: Notify::new(),
        }
    }
}

impl SharedCounters {
    pub fn all_lanes_connected(&self) -> bool {
        self.lifecycle_connected.load(Ordering::Acquire)
            && self.work_connected.load(Ordering::Acquire)
            && self.drops_connected.load(Ordering::Acquire)
    }
}

pub struct IpcServers {
    pub paths: LanePaths,
    pub lifecycle_tx: mpsc::Sender<LifecycleEnvelope>,
    pub work_notify: Arc<Notify>,
    pub drops_notify: Arc<Notify>,
    pub counters: Arc<SharedCounters>,
    shutdown_tx: watch::Sender<bool>,
    tasks: Vec<JoinHandle<()>>,
}

impl IpcServers {
    pub fn start(
        socket_dir: &Path,
        pipeline: Arc<Mutex<IntakePipeline>>,
    ) -> std::io::Result<Self> {
        let paths = LanePaths::in_dir(socket_dir);
        let lifecycle_listener = bind_unix_listener(&paths.lifecycle)?;
        let work_listener = bind_unix_listener(&paths.work)?;
        let drops_listener = bind_unix_listener(&paths.drops)?;

        let (lifecycle_tx, lifecycle_rx) = mpsc::channel::<LifecycleEnvelope>(4096);
        let work_notify = Arc::new(Notify::new());
        let drops_notify = Arc::new(Notify::new());
        let (shutdown_tx, shutdown_rx) = watch::channel(false);
        let counters = Arc::new(SharedCounters::default());

        let t_lifecycle = tokio::spawn(run_lifecycle_lane(
            lifecycle_listener,
            lifecycle_rx,
            Arc::clone(&counters),
            shutdown_rx.clone(),
        ));
        let t_work = tokio::spawn(run_work_lane(
            work_listener,
            Arc::clone(&pipeline),
            Arc::clone(&work_notify),
            Arc::clone(&drops_notify),
            Arc::clone(&counters),
            shutdown_rx.clone(),
        ));
        let t_drops = tokio::spawn(run_drops_lane(
            drops_listener,
            Arc::clone(&pipeline),
            Arc::clone(&drops_notify),
            Arc::clone(&counters),
            shutdown_rx,
        ));

        Ok(Self {
            paths,
            lifecycle_tx,
            work_notify,
            drops_notify,
            counters,
            shutdown_tx,
            tasks: vec![t_lifecycle, t_work, t_drops],
        })
    }

    pub async fn shutdown(self) {
        let _ = self.shutdown_tx.send(true);
        self.work_notify.notify_waiters();
        self.drops_notify.notify_waiters();
        drop(self.lifecycle_tx);
        for task in self.tasks {
            let _ = task.await;
        }
        let _ = std::fs::remove_file(&self.paths.lifecycle);
        let _ = std::fs::remove_file(&self.paths.work);
        let _ = std::fs::remove_file(&self.paths.drops);
    }
}

async fn run_lifecycle_lane(
    listener: UnixListener,
    mut rx: mpsc::Receiver<LifecycleEnvelope>,
    counters: Arc<SharedCounters>,
    mut shutdown: watch::Receiver<bool>,
) {
    let mut active_client: Option<UnixStream> = None;

    loop {
        if *shutdown.borrow() {
            while let Ok(env) = rx.try_recv() {
                if let Some(stream) = active_client.as_mut() {
                    if write_json_frame(stream, &env).await.is_ok() {
                        counters.lifecycle_emitted.fetch_add(1, Ordering::Relaxed);
                    } else {
                        active_client = None;
                    }
                }
            }
            break;
        }
        tokio::select! {
            _ = shutdown.changed() => {
                // Drain any remaining queued lifecycle envelopes before exiting.
                while let Ok(env) = rx.try_recv() {
                    if let Some(stream) = active_client.as_mut() {
                        if write_json_frame(stream, &env).await.is_ok() {
                            counters.lifecycle_emitted.fetch_add(1, Ordering::Relaxed);
                        } else {
                            active_client = None;
                        }
                    }
                }
                break;
            }
            accepted = listener.accept() => {
                if let Ok((stream, _)) = accepted {
                    active_client = Some(stream);
                    counters.lifecycle_connected.store(true, Ordering::Release);
                    counters.connect_notify.notify_waiters();
                }
            }
            maybe_env = rx.recv() => {
                match maybe_env {
                    Some(env) => {
                        if let Some(stream) = active_client.as_mut() {
                            if write_json_frame(stream, &env).await.is_ok() {
                                counters.lifecycle_emitted.fetch_add(1, Ordering::Relaxed);
                            } else {
                                active_client = None;
                            }
                        }
                    }
                    None => break,
                }
            }
        }
    }
}

async fn run_work_lane(
    listener: UnixListener,
    pipeline: Arc<Mutex<IntakePipeline>>,
    work_notify: Arc<Notify>,
    drops_notify: Arc<Notify>,
    counters: Arc<SharedCounters>,
    mut shutdown: watch::Receiver<bool>,
) {
    loop {
        if *shutdown.borrow() {
            return;
        }
        let stream = tokio::select! {
            _ = shutdown.changed() => return,
            accepted = listener.accept() => {
                match accepted {
                    Ok((s, _)) => {
                        counters.work_connected.store(true, Ordering::Release);
                        counters.connect_notify.notify_waiters();
                        s
                    }
                    Err(_) => continue,
                }
            }
        };

        let (mut reader, mut writer) = stream.into_split();
        let mut credits: u64 = 0;

        loop {
            if *shutdown.borrow() {
                return;
            }
            // Dispatch while we have credits and surviving queued RFQs.
            let mut dispatched_any = false;
            while credits > 0 {
                let (env_opt, ring_len) = {
                    let mut p = pipeline.lock().expect("pipeline mutex poisoned");
                    let env = p.pop_for_dispatch(wall_ts(), mono_raw_ns());
                    (env, p.drops.len())
                };
                if ring_len >= DEFAULT_DROP_BATCH_SIZE {
                    drops_notify.notify_one();
                }
                match env_opt {
                    Some(env) => {
                        if write_json_frame(&mut writer, &env).await.is_err() {
                            // Client disconnected before accepting dispatch; exit client loop.
                            credits = 0;
                            break;
                        }
                        credits -= 1;
                        counters.work_dispatched.fetch_add(1, Ordering::Relaxed);
                        dispatched_any = true;
                    }
                    None => break,
                }
            }
            if dispatched_any {
                continue;
            }

            tokio::select! {
                _ = shutdown.changed() => return,
                _ = work_notify.notified() => {
                    // Loop back and try dispatching with available credits.
                }
                frame_res = read_frame(&mut reader) => {
                    match frame_res {
                        Ok(Some(bytes)) => {
                            if let Ok(msg) = serde_json::from_slice::<WorkControlMsg>(&bytes) {
                                if let Some(ref rid) = msg.rfq_id {
                                    pipeline.lock().expect("pipeline mutex poisoned").release_active(rid);
                                }
                                if let Some(ref rid) = msg.done_rfq_id {
                                    pipeline.lock().expect("pipeline mutex poisoned").release_active(rid);
                                }
                                if msg.msg_type == "credit" && msg.n > 0 {
                                    credits = credits.saturating_add(msg.n);
                                }
                            }
                        }
                        Ok(None) | Err(_) => {
                            // Client closed or errored; accept next core connection.
                            break;
                        }
                    }
                }
            }
        }
    }
}

async fn flush_drops_to_stream(
    stream: &mut UnixStream,
    pipeline: &Arc<Mutex<IntakePipeline>>,
    counters: &Arc<SharedCounters>,
    drain_all: bool,
) -> bool {
    loop {
        let batch = {
            let mut p = pipeline.lock().expect("pipeline mutex poisoned");
            if p.drops.is_empty() {
                return true;
            }
            p.drops.drain_batch(DEFAULT_DROP_BATCH_SIZE)
        };
        if batch.is_empty() {
            return true;
        }
        let n = batch.len() as u64;
        let env = DropsEnvelope {
            env_type: "drops".to_owned(),
            drops: batch,
        };
        if write_json_frame(stream, &env).await.is_err() {
            return false;
        }
        counters.drops_emitted.fetch_add(n, Ordering::Relaxed);
        if !drain_all {
            let remaining = pipeline.lock().expect("pipeline mutex poisoned").drops.len();
            if remaining < DEFAULT_DROP_BATCH_SIZE {
                return true;
            }
        }
    }
}

async fn run_drops_lane(
    listener: UnixListener,
    pipeline: Arc<Mutex<IntakePipeline>>,
    drops_notify: Arc<Notify>,
    counters: Arc<SharedCounters>,
    mut shutdown: watch::Receiver<bool>,
) {
    let mut active_client: Option<UnixStream> = None;
    let mut interval = tokio::time::interval(Duration::from_millis(DEFAULT_DROP_FLUSH_MS));
    interval.set_missed_tick_behavior(tokio::time::MissedTickBehavior::Skip);

    loop {
        if *shutdown.borrow() {
            if let Some(stream) = active_client.as_mut() {
                let _ = flush_drops_to_stream(stream, &pipeline, &counters, true).await;
            }
            break;
        }
        tokio::select! {
            _ = shutdown.changed() => {
                if let Some(stream) = active_client.as_mut() {
                    let _ = flush_drops_to_stream(stream, &pipeline, &counters, true).await;
                }
                break;
            }
            accepted = listener.accept() => {
                if let Ok((stream, _)) = accepted {
                    active_client = Some(stream);
                    counters.drops_connected.store(true, Ordering::Release);
                    counters.connect_notify.notify_waiters();
                }
            }
            _ = drops_notify.notified() => {
                if let Some(stream) = active_client.as_mut() {
                    if !flush_drops_to_stream(stream, &pipeline, &counters, false).await {
                        active_client = None;
                    }
                }
            }
            _ = interval.tick() => {
                if let Some(stream) = active_client.as_mut() {
                    if !flush_drops_to_stream(stream, &pipeline, &counters, true).await {
                        active_client = None;
                    }
                }
            }
        }
    }
}
