# AGY BRIEF: OPS-226 S2 pure-speed build, Step 2 addendum — HTTPS proxy CONNECT support in s2-intake live mode

Worktree: ~/workspace/beezy/s2-read-budget-wt (repo /home/hatch/workspace/mlb-betting-main)
Crate: beezy-ops/mak02-participation/s2-intake/
Branch: beezy-ops/ops-226-read-budget-build2 (base: fdfa030).
Rust: cargo at ~/.cargo/bin/cargo (export PATH="$HOME/.cargo/bin:$PATH").

Problem (found live during the Step 4 shadow launch, Dec 31 ~00:00Z):
s2-intake --mode live cannot connect on this VM. stderr repeats:
"WS connect failed (IO error: received corrupt message of type
InvalidContentType); reconnecting". Cause: this VM's egress goes
through an HTTP proxy (env HTTPS_PROXY=http://hatch-egress-proxy:3128
in the live runner's environment). The Python runner's websockets
library honors the env proxy for wss://; the Rust intake connects
directly and the intercepted stream is not TLS. Verified: an HTTPS
request to https://external-api-ws.kalshi.com/trade-api/ws/v2 through
the proxy returns 401 (tunnel works). Live mode was never exercised
end to end before the shadow; this is a Step 2 completeness gap.

Fix (src/ws.rs; Cargo.toml/lock may add tokio-rustls 0.26 — it is in
the local cargo cache; use rustls-native-certs for roots, matching
the existing async-tungstenite feature):
- When connecting in live mode, resolve the proxy from the
  environment: HTTPS_PROXY, else https_proxy, else HTTP_PROXY, else
  http_proxy. If NO_PROXY/no_proxy contains the target host, connect
  directly (current behavior). If no proxy is set, connect directly.
- With a proxy: parse http://[userinfo@]host:port (default port 80).
  Open TCP to the proxy, send an HTTP/1.1 CONNECT for
  external-api-ws.kalshi.com:443 with a Host header and, when userinfo
  is present, a Proxy-Authorization: Basic header (base64 of the
  userinfo, URL-decoded). Read the response head (bounded, 8 KB);
  require a 200 status; on any other status, fail the attempt with an
  error that names the status code only.
- Then run TLS over the tunnel with tokio_rustls::TlsConnector
  (ServerName external-api-ws.kalshi.com, native cert roots) and hand
  the TLS stream to async_tungstenite's client_async_with_config with
  the same signed request connect_async builds today (same headers,
  same signing). The broker permit flow, reconnect backoff, ping
  interval, and message handling stay exactly as they are.
- SECURITY: never log the proxy URL, its userinfo, or the
  Proxy-Authorization value — not in errors, not in debug output.
  Error messages may name the proxy host:port and the CONNECT status.
- Replay mode is untouched. Direct (no-proxy) live connects keep
  working via the same code path with a plain TcpStream.

Tests (cargo test must stay green, currently 11/11):
- Unit: proxy URL parsing (with/without userinfo, default port,
  NO_PROXY match) as pure functions.
- Integration: a local test that stands up a fake CONNECT proxy on
  127.0.0.1 (a tokio listener that answers 200 and then pipes bytes)
  in front of a local TLS-less WS echo endpoint is NOT required to do
  full TLS; instead structure the CONNECT handshake as a separable
  async function and test it against the fake proxy: correct request
  line, Host, and Proxy-Authorization presence/absence, 200 accepted,
  407 rejected with a status-only error. The full TLS path is proven
  by the parent's live shadow run, not by unit tests.

After the fix: rebuild the release binary (cargo build --release) so
shadow_launch.py picks it up, run cargo test, and run the Python
suite's intake-related tests to confirm nothing else moved (full
suite if time permits; report the count).

Commit on the branch:
"OPS-226 S2 speed Step 2 addendum: HTTPS proxy CONNECT for live WS (VM egress)"
Report: commit SHA, cargo test count, Python suite count, how the
CONNECT path is structured, and any deviation.
