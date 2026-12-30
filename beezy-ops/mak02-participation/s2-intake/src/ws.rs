use std::sync::{Arc, Mutex};
use std::time::{Duration, SystemTime, UNIX_EPOCH};

use anyhow::{anyhow, Context, Result};
use async_tungstenite::tokio::connect_async;
use async_tungstenite::tungstenite::client::IntoClientRequest;
use async_tungstenite::tungstenite::Message;
use base64::engine::general_purpose::STANDARD as BASE64;
use base64::Engine;
use futures_util::StreamExt;
use http::HeaderValue;
use rand::Rng;
use ring::rand::SystemRandom;
use ring::signature::{RsaKeyPair, RSA_PSS_SHA256};
use tokio::sync::{mpsc, Notify};

use crate::broker::BrokerPermitClient;
use crate::clock::{mono_raw_ns, wall_ts};
use crate::drops::DEFAULT_DROP_BATCH_SIZE;
use crate::pipeline::{IntakePipeline, LifecycleEnvelope};

pub const KALSHI_WS_URL: &str = "wss://external-api-ws.kalshi.com/trade-api/ws/v2";
pub const KALSHI_WS_PATH: &str = "/trade-api/ws/v2";
pub const ENV_KEY_ID: &str = "S2_INTAKE_KALSHI_KEY_ID";
pub const ENV_KEY_PEM: &str = "S2_INTAKE_KALSHI_KEY_PEM";
pub const WS_PING_INTERVAL_S: u64 = 10;

pub struct KalshiCredentials {
    key_id: String,
    key_pair: RsaKeyPair,
    rng: SystemRandom,
}

impl KalshiCredentials {
    /// Load Kalshi credentials once from env vars (live mode only).
    /// Error messages name only the missing variable, never any value.
    pub fn from_env() -> Result<Self> {
        let key_id = std::env::var(ENV_KEY_ID)
            .ok()
            .filter(|s| !s.trim().is_empty())
            .ok_or_else(|| anyhow!("missing required environment variable {ENV_KEY_ID}"))?;
        let pem = std::env::var(ENV_KEY_PEM)
            .ok()
            .filter(|s| !s.trim().is_empty())
            .ok_or_else(|| anyhow!("missing required environment variable {ENV_KEY_PEM}"))?;
        Self::from_key_and_pem(key_id, &pem)
    }

    pub fn from_key_and_pem(key_id: String, pem: &str) -> Result<Self> {
        let pkcs8_der = pem_to_pkcs8_der(pem)?;
        let key_pair = RsaKeyPair::from_pkcs8(&pkcs8_der)
            .map_err(|_| anyhow!("failed to parse RSA private key from {ENV_KEY_PEM}"))?;
        Ok(Self {
            key_id: key_id.trim().to_owned(),
            key_pair,
            rng: SystemRandom::new(),
        })
    }

    pub fn key_id(&self) -> &str {
        &self.key_id
    }

    /// RSA-PSS SHA-256 (MGF1-SHA256, salt_length = 32) base64 signature matching
    /// `mlb/execution/kalshi/client.py:sign`.
    pub fn sign_ws_headers(&self, ts_ms: u64) -> Result<(String, String, String)> {
        let ts_str = ts_ms.to_string();
        let message = format!("{ts_str}GET{KALSHI_WS_PATH}");
        let mut sig = vec![0u8; self.key_pair.public().modulus_len()];
        self.key_pair
            .sign(&RSA_PSS_SHA256, &self.rng, message.as_bytes(), &mut sig)
            .map_err(|_| anyhow!("RSA-PSS signing failed"))?;
        Ok((self.key_id.clone(), ts_str, BASE64.encode(sig)))
    }
}

/// Mirror `mlb/execution/kalshi/rfq_client.py:backoff_delay`.
pub fn backoff_delay(attempt: u32) -> Duration {
    let base = 0.5_f64;
    let cap = 30.0_f64;
    let jitter = 0.25_f64;
    let exp = 2_f64.powi(attempt.min(16) as i32);
    let d = (base * exp).min(cap);
    let r: f64 = rand::rng().random();
    let jittered = d * (1.0 - jitter + 2.0 * jitter * r);
    Duration::from_secs_f64(jittered.max(0.05))
}

/// Parse HTTP `Date` handshake header into `server_date - local_wall_ts` seconds.
pub fn parse_server_offset(date_header: Option<&str>, local_wall: f64) -> Option<f64> {
    let raw = date_header?.trim();
    let server_time: SystemTime = httpdate::parse_http_date(raw).ok()?;
    let server_secs = server_time.duration_since(UNIX_EPOCH).ok()?.as_secs_f64();
    let offset = server_secs - local_wall;
    offset.is_finite().then_some(offset)
}

fn pem_to_pkcs8_der(pem: &str) -> Result<Vec<u8>> {
    let normalized = pem.replace("\\n", "\n");
    let (is_pkcs1, b64) = if normalized.contains("BEGIN PRIVATE KEY") {
        (false, extract_pem_body(&normalized, "BEGIN PRIVATE KEY", "END PRIVATE KEY")?)
    } else if normalized.contains("BEGIN RSA PRIVATE KEY") {
        (true, extract_pem_body(&normalized, "BEGIN RSA PRIVATE KEY", "END RSA PRIVATE KEY")?)
    } else {
        return Err(anyhow!(
            "unsupported PEM block in {ENV_KEY_PEM} (expected PRIVATE KEY or RSA PRIVATE KEY)"
        ));
    };
    let der = BASE64
        .decode(b64.as_bytes())
        .map_err(|_| anyhow!("invalid base64 in {ENV_KEY_PEM}"))?;
    if is_pkcs1 {
        Ok(wrap_pkcs1_in_pkcs8(&der))
    } else {
        Ok(der)
    }
}

fn extract_pem_body(pem: &str, begin: &str, end: &str) -> Result<String> {
    let mut in_body = false;
    let mut out = String::new();
    for line in pem.lines() {
        let t = line.trim();
        if t.contains(begin) {
            in_body = true;
            continue;
        }
        if t.contains(end) {
            break;
        }
        if in_body && !t.is_empty() {
            out.push_str(t);
        }
    }
    if out.is_empty() {
        return Err(anyhow!("empty PEM body in {ENV_KEY_PEM}"));
    }
    Ok(out)
}

fn der_len(len: usize) -> Vec<u8> {
    if len < 0x80 {
        vec![len as u8]
    } else if len <= 0xff {
        vec![0x81, len as u8]
    } else if len <= 0xffff {
        vec![0x82, (len >> 8) as u8, (len & 0xff) as u8]
    } else {
        vec![
            0x83,
            (len >> 16) as u8,
            ((len >> 8) & 0xff) as u8,
            (len & 0xff) as u8,
        ]
    }
}

fn wrap_pkcs1_in_pkcs8(pkcs1: &[u8]) -> Vec<u8> {
    // AlgorithmIdentifier for rsaEncryption (1.2.840.113549.1.1.1) + NULL
    const ALG_ID: &[u8] = &[
        0x30, 0x0d, 0x06, 0x09, 0x2a, 0x86, 0x48, 0x86, 0xf7, 0x0d, 0x01, 0x01, 0x01, 0x05, 0x00,
    ];
    let mut inner = Vec::with_capacity(3 + ALG_ID.len() + 4 + pkcs1.len());
    // version INTEGER 0
    inner.extend_from_slice(&[0x02, 0x01, 0x00]);
    inner.extend_from_slice(ALG_ID);
    // privateKey OCTET STRING
    inner.push(0x04);
    inner.extend_from_slice(&der_len(pkcs1.len()));
    inner.extend_from_slice(pkcs1);

    let mut out = Vec::with_capacity(4 + inner.len());
    out.push(0x30);
    out.extend_from_slice(&der_len(inner.len()));
    out.extend_from_slice(&inner);
    out
}

/// Live Kalshi WebSocket loop gated by the estate rate broker.
pub async fn run_live_ws_loop(
    creds: KalshiCredentials,
    broker: Arc<BrokerPermitClient>,
    pipeline: Arc<Mutex<IntakePipeline>>,
    lifecycle_tx: mpsc::Sender<LifecycleEnvelope>,
    work_notify: Arc<Notify>,
    drops_notify: Arc<Notify>,
    mut shutdown: tokio::sync::watch::Receiver<bool>,
) -> Result<()> {
    #[allow(deprecated)]
    let _ = rustls::crypto::ring::default_provider().install_default();

    let mut attempt: u32 = 0;
    let mut cmd_id: u64 = 0;

    loop {
        if *shutdown.borrow() {
            return Ok(());
        }

        // Fail-closed broker permit before every connect/reconnect.
        if !broker.acquire_ws_connect().await {
            attempt = attempt.saturating_add(1);
            let delay = backoff_delay(attempt);
            eprintln!("s2-intake: broker permit denied; retrying in {delay:?}");
            tokio::select! {
                _ = tokio::time::sleep(delay) => continue,
                _ = shutdown.changed() => return Ok(()),
            }
        }

        let ts_ms = (wall_ts() * 1000.0) as u64;
        let (key_id, ts_str, sig) = creds.sign_ws_headers(ts_ms)?;
        let mut req = KALSHI_WS_URL
            .into_client_request()
            .context("building WS request")?;
        let headers = req.headers_mut();
        headers.insert("KALSHI-ACCESS-KEY", HeaderValue::from_str(&key_id)?);
        headers.insert("KALSHI-ACCESS-TIMESTAMP", HeaderValue::from_str(&ts_str)?);
        headers.insert("KALSHI-ACCESS-SIGNATURE", HeaderValue::from_str(&sig)?);

        match connect_async(req).await {
            Ok((ws_stream, response)) => {
                let local_wall = wall_ts();
                let date_hdr = response
                    .headers()
                    .get("date")
                    .and_then(|v| v.to_str().ok());
                let server_offset = parse_server_offset(date_hdr, local_wall);
                {
                    let mut p = pipeline.lock().expect("pipeline mutex poisoned");
                    p.on_ws_connect(local_wall, server_offset);
                }

                let (mut sink, mut stream) = ws_stream.split();
                cmd_id += 1;
                let sub = serde_json::json!({
                    "id": cmd_id,
                    "cmd": "subscribe",
                    "params": { "channels": ["communications"] }
                });
                if sink.send(Message::Text(sub.to_string().into())).await.is_err() {
                    attempt = attempt.saturating_add(1);
                } else {
                    attempt = 0;
                    let mut ping_iv =
                        tokio::time::interval(Duration::from_secs(WS_PING_INTERVAL_S));
                    ping_iv.tick().await;

                    loop {
                        tokio::select! {
                            _ = shutdown.changed() => {
                                let _ = sink.send(Message::Close(None)).await;
                                return Ok(());
                            }
                            _ = ping_iv.tick() => {
                                if sink.send(Message::Ping(Vec::new().into())).await.is_err() {
                                    break;
                                }
                            }
                            maybe_msg = stream.next() => {
                                match maybe_msg {
                                    Some(Ok(Message::Text(text))) => {
                                        let r_ts = wall_ts();
                                        let r_mono = mono_raw_ns();
                                        let res = {
                                            let mut p = pipeline.lock().expect("pipeline mutex poisoned");
                                            p.ingest_raw(&text, r_ts, r_mono, mono_raw_ns)
                                        };
                                        if let Some(lc) = res.lifecycle {
                                            let _ = lifecycle_tx.try_send(lc);
                                        }
                                        if res.enqueued {
                                            work_notify.notify_one();
                                        }
                                        if res.drop_ring_len >= DEFAULT_DROP_BATCH_SIZE {
                                            drops_notify.notify_one();
                                        }
                                    }
                                    Some(Ok(Message::Ping(payload))) => {
                                        let _ = sink.send(Message::Pong(payload)).await;
                                    }
                                    Some(Ok(Message::Pong(_))) | Some(Ok(Message::Binary(_))) => {}
                                    Some(Ok(Message::Close(_))) | Some(Err(_)) | None => {
                                        break;
                                    }
                                    _ => {}
                                }
                            }
                        }
                    }
                    attempt = attempt.saturating_add(1);
                }
            }
            Err(e) => {
                eprintln!("s2-intake: WS connect failed ({e}); reconnecting");
                attempt = attempt.saturating_add(1);
            }
        }

        let delay = backoff_delay(attempt);
        tokio::select! {
            _ = tokio::time::sleep(delay) => {}
            _ = shutdown.changed() => return Ok(()),
        }
    }
}
