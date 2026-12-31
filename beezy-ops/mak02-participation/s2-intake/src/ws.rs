use std::sync::{Arc, Mutex};
use std::time::{Duration, SystemTime, UNIX_EPOCH};

use anyhow::{anyhow, Context, Result};
use async_tungstenite::tokio::{client_async_with_config, TokioAdapter};
use async_tungstenite::tungstenite::client::IntoClientRequest;
use async_tungstenite::tungstenite::handshake::client::{Request, Response};
use async_tungstenite::tungstenite::Message;
use async_tungstenite::WebSocketStream;
use base64::engine::general_purpose::STANDARD as BASE64;
use base64::Engine;
use futures_util::StreamExt;
use http::HeaderValue;
use rand::Rng;
use ring::rand::SystemRandom;
use ring::signature::{RsaKeyPair, RSA_PSS_SHA256};
use rustls::pki_types::ServerName;
use tokio::io::{AsyncRead, AsyncReadExt, AsyncWrite, AsyncWriteExt};
use tokio::net::TcpStream;
use tokio::sync::{mpsc, Notify};
use tokio_rustls::client::TlsStream;
use tokio_rustls::TlsConnector;

use crate::broker::BrokerPermitClient;
use crate::clock::{mono_raw_ns, wall_ts};
use crate::drops::DEFAULT_DROP_BATCH_SIZE;
use crate::pipeline::{IntakePipeline, LifecycleEnvelope};

pub const KALSHI_WS_URL: &str = "wss://external-api-ws.kalshi.com/trade-api/ws/v2";
pub const KALSHI_WS_HOST: &str = "external-api-ws.kalshi.com";
pub const KALSHI_WS_PORT: u16 = 443;
pub const KALSHI_WS_PATH: &str = "/trade-api/ws/v2";
pub const ENV_KEY_ID: &str = "S2_INTAKE_KALSHI_KEY_ID";
pub const ENV_KEY_PEM: &str = "S2_INTAKE_KALSHI_KEY_PEM";
pub const WS_PING_INTERVAL_S: u64 = 10;
/// Maximum inbound DATA silence tolerated on one Kalshi WS connection
/// before the intake tears it down and reconnects through a fresh broker
/// ws_connect permit.
///
/// Evidence for 30 s (Dec 30, 2026 shadow re-run,
/// S2-SPEED-SHADOW-RERUN-2026-12-30.md, Finding 2): two live connections went
/// silent after ~55 s and ~13 s of flow and never delivered again; with no
/// bound the loop parked in `stream.next()` for 7 and 13 minutes. Healthy
/// communications-channel flow arrives at sub-second cadence in active
/// windows, the intake's own ping interval is 10 s (so 30 s is three missed
/// ping cycles), and the venue's own keepalive-close cadence measured on the
/// Python arm is ~59 s — 30 s detects a swallowed close in half that time.
///
/// Only data frames (Text / Binary) count as activity. Protocol Ping/Pong
/// frames prove the socket lives, not that the subscription delivers — and
/// this intake pings every 10 s, so the venue's pongs would reset a
/// protocol-activity watchdog forever on a data-dead connection. Proven
/// live on the first test of this bound (Dec 31, 2026, shadow expA): zero
/// data frames for 3+ minutes, no trip, while the live arm's data flow
/// continued. The failure being bounded is data silence, so the bound is
/// on data.
pub const WS_INACTIVITY_BOUND_S: f64 = 30.0;
const CONNECT_HEAD_MAX_BYTES: usize = 8 * 1024;

/// Tracks inbound activity on one WS connection and decides when the
/// inactivity bound has been exceeded. Pure and unit-testable.
pub struct InactivityWatchdog {
    bound: Duration,
    last_activity: tokio::time::Instant,
}

impl InactivityWatchdog {
    pub fn new(bound: Duration) -> Self {
        Self {
            bound,
            last_activity: tokio::time::Instant::now(),
        }
    }

    pub fn note_activity(&mut self) {
        self.last_activity = tokio::time::Instant::now();
    }

    pub fn deadline(&self) -> tokio::time::Instant {
        self.last_activity + self.bound
    }

    pub fn expired(&self, now: tokio::time::Instant) -> bool {
        now >= self.deadline()
    }

    pub fn bound(&self) -> Duration {
        self.bound
    }
}

/// Parsed HTTP egress proxy configuration.
///
/// Security: `proxy_auth_basic` is kept private and intentionally omitted from
/// `Debug` output and error messages.
#[derive(Clone, PartialEq, Eq)]
pub struct ProxyConfig {
    pub host: String,
    pub port: u16,
    proxy_auth_basic: Option<String>,
}

impl ProxyConfig {
    pub fn host_port(&self) -> String {
        if self.host.contains(':') && !self.host.starts_with('[') {
            format!("[{}]:{}", self.host, self.port)
        } else {
            format!("{}:{}", self.host, self.port)
        }
    }

    pub fn has_auth(&self) -> bool {
        self.proxy_auth_basic.is_some()
    }
}

impl std::fmt::Debug for ProxyConfig {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_struct("ProxyConfig")
            .field("host", &self.host)
            .field("port", &self.port)
            .field("has_auth", &self.proxy_auth_basic.is_some())
            .finish()
    }
}

fn hex_val(b: u8) -> Option<u8> {
    match b {
        b'0'..=b'9' => Some(b - b'0'),
        b'a'..=b'f' => Some(b - b'a' + 10),
        b'A'..=b'F' => Some(b - b'A' + 10),
        _ => None,
    }
}

fn percent_decode_bytes(input: &str) -> Result<Vec<u8>> {
    let bytes = input.as_bytes();
    let mut out = Vec::with_capacity(bytes.len());
    let mut i = 0;
    while i < bytes.len() {
        if bytes[i] == b'%' {
            if i + 2 >= bytes.len() {
                return Err(anyhow!("invalid percent-encoding in proxy URL"));
            }
            let hi = hex_val(bytes[i + 1])
                .ok_or_else(|| anyhow!("invalid percent-encoding in proxy URL"))?;
            let lo = hex_val(bytes[i + 2])
                .ok_or_else(|| anyhow!("invalid percent-encoding in proxy URL"))?;
            out.push((hi << 4) | lo);
            i += 3;
        } else {
            out.push(bytes[i]);
            i += 1;
        }
    }
    Ok(out)
}

/// Parse an `http://[userinfo@]host[:port]` proxy URL (default port 80).
/// Errors never echo the proxy URL or userinfo.
pub fn parse_proxy_url(raw: &str) -> Result<ProxyConfig> {
    let trimmed = raw.trim();
    if trimmed.is_empty() {
        return Err(anyhow!("empty proxy URL"));
    }
    let rest = if trimmed.len() >= 7 && trimmed[..7].eq_ignore_ascii_case("http://") {
        &trimmed[7..]
    } else {
        return Err(anyhow!("unsupported proxy URL scheme (expected http://)"));
    };

    // Strip any path, query, or fragment.
    let authority_end = rest.find(['/', '?', '#']).unwrap_or(rest.len());
    let authority = &rest[..authority_end];

    let (proxy_auth_basic, hostport) = match authority.rsplit_once('@') {
        Some((userinfo, hp)) => {
            let auth = if userinfo.is_empty() {
                None
            } else {
                let decoded = percent_decode_bytes(userinfo)?;
                Some(format!("Basic {}", BASE64.encode(decoded)))
            };
            (auth, hp)
        }
        None => (None, authority),
    };

    let (host, port) = if let Some(after_open) = hostport.strip_prefix('[') {
        let (addr, tail) = after_open
            .split_once(']')
            .ok_or_else(|| anyhow!("unterminated IPv6 literal in proxy URL"))?;
        let port = if tail.is_empty() {
            80
        } else if let Some(p_str) = tail.strip_prefix(':') {
            if p_str.is_empty() {
                80
            } else {
                let p: u16 = p_str
                    .parse()
                    .map_err(|_| anyhow!("invalid port in proxy URL"))?;
                if p == 0 {
                    return Err(anyhow!("invalid port in proxy URL"));
                }
                p
            }
        } else {
            return Err(anyhow!("invalid port in proxy URL"));
        };
        (addr, port)
    } else if let Some((h, p_str)) = hostport.rsplit_once(':') {
        let port = if p_str.is_empty() {
            80
        } else {
            let p: u16 = p_str
                .parse()
                .map_err(|_| anyhow!("invalid port in proxy URL"))?;
            if p == 0 {
                return Err(anyhow!("invalid port in proxy URL"));
            }
            p
        };
        (h, port)
    } else {
        (hostport, 80)
    };

    if host.is_empty() {
        return Err(anyhow!("missing host in proxy URL"));
    }
    if host.bytes().any(|b| b <= b' ' || b == 0x7f) {
        return Err(anyhow!("invalid character in proxy host"));
    }

    Ok(ProxyConfig {
        host: host.to_owned(),
        port,
        proxy_auth_basic,
    })
}

/// Return true if a comma-separated `NO_PROXY` list bypasses the proxy for `target_host`.
pub fn no_proxy_matches(no_proxy: &str, target_host: &str) -> bool {
    let target = target_host
        .trim()
        .trim_end_matches('.')
        .to_ascii_lowercase();
    if target.is_empty() {
        return false;
    }

    for raw_entry in no_proxy.split(',') {
        let mut entry = raw_entry.trim();
        if entry.is_empty() {
            continue;
        }
        if entry == "*" {
            return true;
        }

        // Strip optional :port suffix (supporting [ipv6]:port and host:port).
        if let Some(after_open) = entry.strip_prefix('[') {
            if let Some((addr, _)) = after_open.split_once(']') {
                entry = addr;
            }
        } else if let Some((h, p)) = entry.rsplit_once(':') {
            if !h.contains(':') && !p.is_empty() && p.bytes().all(|b| b.is_ascii_digit()) {
                entry = h;
            }
        }

        let entry = entry.trim_end_matches('.').to_ascii_lowercase();
        if entry.is_empty() {
            continue;
        }

        if let Some(domain) = entry.strip_prefix('.') {
            if !domain.is_empty() && (target == domain || target.ends_with(&entry)) {
                return true;
            }
        } else if target == entry
            || (target.len() > entry.len()
                && target.ends_with(&entry)
                && target.as_bytes()[target.len() - entry.len() - 1] == b'.')
        {
            return true;
        }
    }
    false
}

/// Pure env-lookup helper for resolving the egress proxy for `target_host`.
///
/// Precedence:
/// - Bypass if `NO_PROXY` (else `no_proxy`) matches `target_host`.
/// - Otherwise pick first non-empty of `HTTPS_PROXY`, `https_proxy`, `HTTP_PROXY`, `http_proxy`.
pub fn resolve_proxy_from_vars(
    get_var: impl Fn(&str) -> Option<String>,
    target_host: &str,
) -> Result<Option<ProxyConfig>> {
    let no_proxy = get_var("NO_PROXY")
        .filter(|s| !s.trim().is_empty())
        .or_else(|| get_var("no_proxy").filter(|s| !s.trim().is_empty()));
    if let Some(np) = no_proxy {
        if no_proxy_matches(&np, target_host) {
            return Ok(None);
        }
    }

    let raw_proxy = ["HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy"]
        .into_iter()
        .find_map(|k| get_var(k).filter(|s| !s.trim().is_empty()));

    match raw_proxy {
        Some(raw) => Ok(Some(parse_proxy_url(&raw)?)),
        None => Ok(None),
    }
}

/// Resolve the egress proxy from process environment variables.
pub fn resolve_proxy_for_host(target_host: &str) -> Result<Option<ProxyConfig>> {
    resolve_proxy_from_vars(|k| std::env::var(k).ok(), target_host)
}

fn parse_connect_status_code(status_line: &str) -> Option<u16> {
    let rest = status_line
        .strip_prefix("HTTP/1.1 ")
        .or_else(|| status_line.strip_prefix("HTTP/1.0 "))?;
    if rest.len() < 3 {
        return None;
    }
    let code_bytes = &rest.as_bytes()[..3];
    if !code_bytes.iter().all(|b| b.is_ascii_digit()) {
        return None;
    }
    if rest.len() > 3 && rest.as_bytes()[3] != b' ' {
        return None;
    }
    rest[..3].parse::<u16>().ok()
}

/// Perform an HTTP/1.1 `CONNECT` handshake over an already-connected stream.
///
/// Reads the response head one byte at a time (bounded to 8 KB) so bytes sent
/// immediately after `\r\n\r\n` (e.g. TLS records) are left unread in `stream`.
/// Security: error messages may include `proxy.host_port()` and the numeric HTTP
/// status code, never the proxy URL, userinfo, `Proxy-Authorization` header, or
/// response text.
pub async fn http_connect_tunnel<S>(
    stream: &mut S,
    target_host: &str,
    target_port: u16,
    proxy: &ProxyConfig,
) -> Result<()>
where
    S: AsyncRead + AsyncWrite + Unpin,
{
    let hp = proxy.host_port();
    let authority = format!("{target_host}:{target_port}");
    let mut req = format!("CONNECT {authority} HTTP/1.1\r\nHost: {authority}\r\n");
    if let Some(auth) = &proxy.proxy_auth_basic {
        req.push_str("Proxy-Authorization: ");
        req.push_str(auth);
        req.push_str("\r\n");
    }
    req.push_str("\r\n");

    stream
        .write_all(req.as_bytes())
        .await
        .map_err(|e| anyhow!("failed to send CONNECT request to proxy {hp}: {e}"))?;
    stream
        .flush()
        .await
        .map_err(|e| anyhow!("failed to flush CONNECT request to proxy {hp}: {e}"))?;

    let mut head = Vec::with_capacity(256);
    let mut byte = [0u8; 1];
    loop {
        let n = stream
            .read(&mut byte)
            .await
            .map_err(|e| anyhow!("failed to read CONNECT response from proxy {hp}: {e}"))?;
        if n == 0 {
            return Err(anyhow!(
                "proxy {hp} closed connection during CONNECT handshake"
            ));
        }
        head.push(byte[0]);
        if head.ends_with(b"\r\n\r\n") {
            break;
        }
        if head.len() >= CONNECT_HEAD_MAX_BYTES {
            return Err(anyhow!(
                "proxy {hp} CONNECT response head exceeded {CONNECT_HEAD_MAX_BYTES} bytes"
            ));
        }
    }

    let head_str = std::str::from_utf8(&head)
        .map_err(|_| anyhow!("malformed HTTP CONNECT response from proxy {hp}"))?;
    let status_line = head_str
        .split("\r\n")
        .next()
        .ok_or_else(|| anyhow!("malformed HTTP CONNECT response from proxy {hp}"))?;
    let status = parse_connect_status_code(status_line)
        .ok_or_else(|| anyhow!("malformed HTTP CONNECT response from proxy {hp}"))?;

    if status != 200 {
        return Err(anyhow!("proxy {hp} CONNECT failed with status {status}"));
    }
    Ok(())
}

fn build_tls_connector() -> Result<TlsConnector> {
    let mut root_store = rustls::RootCertStore::empty();
    let native_certs = rustls_native_certs::load_native_certs();
    let (added, _ignored) = root_store.add_parsable_certificates(native_certs.certs);
    if added == 0 {
        if let Some(err) = native_certs.errors.into_iter().next() {
            return Err(anyhow!("failed to load native root certificates: {err}"));
        }
        return Err(anyhow!("no native root certificates found"));
    }
    let config = rustls::ClientConfig::builder_with_provider(Arc::new(
        rustls::crypto::ring::default_provider(),
    ))
    .with_safe_default_protocol_versions()
    .map_err(|_| anyhow!("failed to configure TLS protocol versions"))?
    .with_root_certificates(root_store)
    .with_no_client_auth();
    Ok(TlsConnector::from(Arc::new(config)))
}

/// Open a TCP stream (directly or via HTTP CONNECT proxy), upgrade it with TLS
/// using native root certs, and complete the WebSocket client handshake.
async fn connect_kalshi_ws(
    req: Request,
    tls_connector: &TlsConnector,
) -> Result<(WebSocketStream<TokioAdapter<TlsStream<TcpStream>>>, Response)> {
    let tcp = match resolve_proxy_for_host(KALSHI_WS_HOST)? {
        Some(proxy) => {
            let hp = proxy.host_port();
            let mut stream = TcpStream::connect((proxy.host.as_str(), proxy.port))
                .await
                .map_err(|e| anyhow!("TCP connect to proxy {hp} failed: {e}"))?;
            http_connect_tunnel(&mut stream, KALSHI_WS_HOST, KALSHI_WS_PORT, &proxy).await?;
            stream
        }
        None => TcpStream::connect((KALSHI_WS_HOST, KALSHI_WS_PORT))
            .await
            .map_err(|e| {
                anyhow!("TCP connect to {KALSHI_WS_HOST}:{KALSHI_WS_PORT} failed: {e}")
            })?,
    };

    let server_name = ServerName::try_from(KALSHI_WS_HOST)
        .map_err(|_| anyhow!("invalid TLS server name"))?
        .to_owned();
    let tls = tls_connector
        .connect(server_name, tcp)
        .await
        .map_err(|e| anyhow!("TLS handshake failed: {e}"))?;

    client_async_with_config(req, tls, None)
        .await
        .map_err(|e| anyhow!("WS handshake failed: {e}"))
}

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
    let tls_connector = build_tls_connector()?;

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

        match connect_kalshi_ws(req, &tls_connector).await {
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
                    let mut watchdog =
                        InactivityWatchdog::new(Duration::from_secs_f64(WS_INACTIVITY_BOUND_S));
                    let mut end_by_inactivity = false;

                    loop {
                        tokio::select! {
                            _ = shutdown.changed() => {
                                let _ = sink.send(Message::Close(None)).await;
                                return Ok(());
                            }
                            _ = tokio::time::sleep_until(watchdog.deadline()) => {
                                // No inbound frame for WS_INACTIVITY_BOUND_S:
                                // the connection is dead or its close was
                                // swallowed by the proxy tunnel. Tear it down;
                                // the outer loop reconnects via a fresh
                                // broker ws_connect permit.
                                end_by_inactivity = true;
                                break;
                            }
                            _ = ping_iv.tick() => {
                                if sink.send(Message::Ping(Vec::new().into())).await.is_err() {
                                    break;
                                }
                            }
                            maybe_msg = stream.next() => {
                                match &maybe_msg {
                                    // Only data frames reset the inactivity
                                    // watchdog (see WS_INACTIVITY_BOUND_S).
                                    Some(Ok(Message::Text(_))) | Some(Ok(Message::Binary(_))) => {
                                        watchdog.note_activity();
                                    }
                                    _ => {}
                                }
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
                    {
                        let mut p = pipeline.lock().expect("pipeline mutex poisoned");
                        if end_by_inactivity {
                            p.note_inactivity_reconnect();
                            eprintln!(
                                "s2-intake: no inbound frame for {}s (WS_INACTIVITY_BOUND_S); \
                                 closing connection and reconnecting via broker permit",
                                WS_INACTIVITY_BOUND_S
                            );
                        } else {
                            p.note_stream_end_reconnect();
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
