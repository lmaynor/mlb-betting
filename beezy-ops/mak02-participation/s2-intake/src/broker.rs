use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};
use std::time::Duration;

use serde::{Deserialize, Serialize};
use tokio::io::{AsyncBufReadExt, AsyncWriteExt, BufReader};
use tokio::net::UnixStream;

pub const BROKER_CONSUMER_ID: &str = "ops226_s2_intake";
pub const BROKER_TIER: u8 = 0;
pub const BROKER_BUCKET: &str = "read_general";
pub const BROKER_TIMEOUT_S: f64 = 5.0;

#[derive(Debug, Serialize)]
pub struct AcquireRequest<'a> {
    pub op: &'static str,
    pub consumer_id: &'a str,
    pub tier: u8,
    pub bucket: &'a str,
    pub timeout_s: f64,
}

#[derive(Debug, Deserialize)]
struct AcquireResponse {
    ok: bool,
}

/// Fail-closed Unix-domain socket client for the estate Kalshi rate broker.
pub struct BrokerPermitClient {
    socket_path: PathBuf,
    rpc_timeout: Duration,
    pub permits_granted: AtomicU64,
    pub permits_denied: AtomicU64,
}

impl BrokerPermitClient {
    pub fn new(socket_path: impl AsRef<Path>) -> Self {
        Self {
            socket_path: socket_path.as_ref().to_path_buf(),
            rpc_timeout: Duration::from_secs_f64(BROKER_TIMEOUT_S + 1.0),
            permits_granted: AtomicU64::new(0),
            permits_denied: AtomicU64::new(0),
        }
    }

    pub fn socket_path(&self) -> &Path {
        &self.socket_path
    }

    /// Acquire one WS-connect permit from the rate broker.
    /// Strictly fail-closed: any error or `ok: false` denies the connect.
    pub async fn acquire_ws_connect(&self) -> bool {
        let granted = match tokio::time::timeout(self.rpc_timeout, self.acquire_once()).await {
            Ok(Ok(ok)) => ok,
            _ => false,
        };
        if granted {
            self.permits_granted.fetch_add(1, Ordering::Relaxed);
        } else {
            self.permits_denied.fetch_add(1, Ordering::Relaxed);
        }
        granted
    }

    async fn acquire_once(&self) -> std::io::Result<bool> {
        let stream = UnixStream::connect(&self.socket_path).await?;
        let (reader, mut writer) = stream.into_split();

        let req = AcquireRequest {
            op: "acquire",
            consumer_id: BROKER_CONSUMER_ID,
            tier: BROKER_TIER,
            bucket: BROKER_BUCKET,
            timeout_s: BROKER_TIMEOUT_S,
        };
        let mut line = serde_json::to_vec(&req)
            .map_err(|e| std::io::Error::new(std::io::ErrorKind::InvalidData, e))?;
        line.push(b'\n');
        writer.write_all(&line).await?;
        writer.flush().await?;

        let mut buf_reader = BufReader::new(reader);
        let mut resp_line = String::new();
        let n = buf_reader.read_line(&mut resp_line).await?;
        if n == 0 {
            return Ok(false);
        }
        let parsed: AcquireResponse = match serde_json::from_str(&resp_line) {
            Ok(p) => p,
            Err(_) => return Ok(false),
        };
        Ok(parsed.ok)
    }

    pub fn granted(&self) -> u64 {
        self.permits_granted.load(Ordering::Relaxed)
    }

    pub fn denied(&self) -> u64 {
        self.permits_denied.load(Ordering::Relaxed)
    }
}
