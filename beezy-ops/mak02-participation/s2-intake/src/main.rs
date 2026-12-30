use std::path::PathBuf;
use std::sync::{Arc, Mutex};

use anyhow::{anyhow, bail, Result};

use s2_intake::broker::BrokerPermitClient;
use s2_intake::clock::wall_ts;
use s2_intake::ipc::IpcServers;
use s2_intake::pipeline::{IntakeConfig, IntakePipeline, DEFAULT_FRESHNESS_BOUND_S};
use s2_intake::replay::run_replay;
use s2_intake::ws::{run_live_ws_loop, KalshiCredentials};

enum Mode {
    Replay,
    Live,
}

struct CliArgs {
    mode: Mode,
    replay_file: Option<PathBuf>,
    metrics_out: Option<PathBuf>,
    socket_dir: Option<PathBuf>,
    broker_socket: Option<PathBuf>,
    freshness_bound_s: f64,
    credit_rate: Option<f64>,
}

fn print_help() {
    println!(
        "\
s2-intake -- OPS-226 S2 pure-speed Rust WebSocket intake front-end

USAGE:
  s2-intake --mode replay --replay-file <F> --metrics-out <M> [--socket-dir <D>]
            [--freshness-bound-s <S>] [--credit-rate <R>]
  s2-intake --mode live --socket-dir <D> --broker-socket <P>
            [--freshness-bound-s <S>]

OPTIONS:
  --mode <replay|live>         Run mode (required)
  --replay-file <path>         NDJSON replay input file (replay mode)
  --metrics-out <path>         Output JSON metrics path (replay mode)
  --socket-dir <path>          Directory for lifecycle.sock, work.sock, drops.sock
  --broker-socket <path>       Kalshi rate-broker Unix socket path (live mode)
  --freshness-bound-s <float>  Venue-age freshness bound in seconds (default: {DEFAULT_FRESHNESS_BOUND_S})
  --credit-rate <float>        Optional dispatch credit rate/sec (replay mode; default: 3-credit window)
  -h, --help                   Show this help text

LIVE MODE ENV:
  S2_INTAKE_KALSHI_KEY_ID      Kalshi API key id (required in live mode)
  S2_INTAKE_KALSHI_KEY_PEM     Kalshi RSA private key PEM text (required in live mode)
"
    );
}

fn parse_args() -> Result<CliArgs> {
    let mut mode: Option<Mode> = None;
    let mut replay_file: Option<PathBuf> = None;
    let mut metrics_out: Option<PathBuf> = None;
    let mut socket_dir: Option<PathBuf> = None;
    let mut broker_socket: Option<PathBuf> = None;
    let mut freshness_bound_s: f64 = DEFAULT_FRESHNESS_BOUND_S;
    let mut credit_rate: Option<f64> = None;

    let mut it = std::env::args().skip(1);
    while let Some(arg) = it.next() {
        match arg.as_str() {
            "-h" | "--help" => {
                print_help();
                std::process::exit(0);
            }
            "--mode" => {
                let v = it.next().ok_or_else(|| anyhow!("--mode requires a value"))?;
                mode = Some(match v.as_str() {
                    "replay" => Mode::Replay,
                    "live" => Mode::Live,
                    other => bail!("invalid --mode: {other} (expected replay|live)"),
                });
            }
            "--replay-file" => {
                replay_file = Some(PathBuf::from(
                    it.next().ok_or_else(|| anyhow!("--replay-file requires a value"))?,
                ));
            }
            "--metrics-out" => {
                metrics_out = Some(PathBuf::from(
                    it.next().ok_or_else(|| anyhow!("--metrics-out requires a value"))?,
                ));
            }
            "--socket-dir" => {
                socket_dir = Some(PathBuf::from(
                    it.next().ok_or_else(|| anyhow!("--socket-dir requires a value"))?,
                ));
            }
            "--broker-socket" => {
                broker_socket = Some(PathBuf::from(
                    it.next().ok_or_else(|| anyhow!("--broker-socket requires a value"))?,
                ));
            }
            "--freshness-bound-s" => {
                let v = it
                    .next()
                    .ok_or_else(|| anyhow!("--freshness-bound-s requires a value"))?;
                let f: f64 = v.parse()?;
                if !f.is_finite() || f <= 0.0 {
                    bail!("--freshness-bound-s must be a positive finite number");
                }
                freshness_bound_s = f;
            }
            "--credit-rate" => {
                let v = it
                    .next()
                    .ok_or_else(|| anyhow!("--credit-rate requires a value"))?;
                let f: f64 = v.parse()?;
                if !f.is_finite() || f <= 0.0 {
                    bail!("--credit-rate must be a positive finite number");
                }
                credit_rate = Some(f);
            }
            other => bail!("unknown argument: {other}"),
        }
    }

    let mode = mode.ok_or_else(|| anyhow!("--mode is required (use --help for usage)"))?;
    Ok(CliArgs {
        mode,
        replay_file,
        metrics_out,
        socket_dir,
        broker_socket,
        freshness_bound_s,
        credit_rate,
    })
}

#[tokio::main]
async fn main() -> Result<()> {
    let args = parse_args()?;
    match args.mode {
        Mode::Replay => {
            let replay_file = args
                .replay_file
                .ok_or_else(|| anyhow!("--replay-file is required in replay mode"))?;
            let metrics_out = args
                .metrics_out
                .ok_or_else(|| anyhow!("--metrics-out is required in replay mode"))?;
            let metrics = run_replay(
                &replay_file,
                &metrics_out,
                args.socket_dir.as_deref(),
                args.freshness_bound_s,
                args.credit_rate,
            )
            .await?;
            println!(
                "s2-intake replay complete: frames_in={} dispatched={} drops_emitted={} drops_received={} stage1_p95_ms={:.3} stage1_p99_ms={:.3} peak_rss_mb={}",
                metrics.frames_in,
                metrics.dispatched_by_intake,
                metrics.drops_emitted,
                metrics.drops_received_by_consumer,
                metrics.stage1_ms.p95,
                metrics.stage1_ms.p99,
                metrics
                    .peak_rss_mb
                    .map(|m| format!("{m:.2}"))
                    .unwrap_or_else(|| "n/a".to_owned()),
            );
            Ok(())
        }
        Mode::Live => {
            let socket_dir = args
                .socket_dir
                .ok_or_else(|| anyhow!("--socket-dir is required in live mode"))?;
            let broker_socket = args
                .broker_socket
                .ok_or_else(|| anyhow!("--broker-socket is required in live mode"))?;
            let creds = KalshiCredentials::from_env()?;
            let broker = Arc::new(BrokerPermitClient::new(broker_socket));

            let mut cfg = IntakeConfig::default();
            cfg.freshness_bound_s = args.freshness_bound_s;
            let pipeline = Arc::new(Mutex::new(IntakePipeline::new(cfg, wall_ts(), 0.0)));
            let ipc = IpcServers::start(&socket_dir, Arc::clone(&pipeline))?;

            let (shutdown_tx, shutdown_rx) = tokio::sync::watch::channel(false);
            let ws_task = tokio::spawn(run_live_ws_loop(
                creds,
                broker,
                Arc::clone(&pipeline),
                ipc.lifecycle_tx.clone(),
                Arc::clone(&ipc.work_notify),
                Arc::clone(&ipc.drops_notify),
                shutdown_rx,
            ));

            #[cfg(unix)]
            {
                let mut sigterm =
                    tokio::signal::unix::signal(tokio::signal::unix::SignalKind::terminate())?;
                tokio::select! {
                    _ = tokio::signal::ctrl_c() => {}
                    _ = sigterm.recv() => {}
                }
            }
            #[cfg(not(unix))]
            {
                tokio::signal::ctrl_c().await?;
            }

            let _ = shutdown_tx.send(true);
            let _ = ws_task.await;
            ipc.shutdown().await;
            Ok(())
        }
    }
}
