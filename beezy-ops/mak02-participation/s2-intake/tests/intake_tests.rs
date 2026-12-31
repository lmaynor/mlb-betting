use std::path::PathBuf;
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

use s2_intake::broker::BrokerPermitClient;
use s2_intake::clock::parse_venue_created_ts;
use s2_intake::drops::{DropRecord, DropsEnvelope, DropsRing};
use s2_intake::framing::{read_frame, write_json_frame};
use s2_intake::ipc::{IpcServers, LanePaths};
use s2_intake::pipeline::{IntakeConfig, IntakePipeline};
use s2_intake::queue::{BoundedNewestQueue, QueueEntry};
use s2_intake::screens::{
    REASON_DUPLICATE_AT_INTAKE, REASON_NOT_NBA, REASON_RFQ_DELETED_EVICTED,
    REASON_STALE_AT_INTAKE, REASON_UNPARSED_AT_INTAKE,
};
use s2_intake::ws::{
    backoff_delay, http_connect_tunnel, no_proxy_matches, parse_proxy_url, parse_server_offset,
    resolve_proxy_from_vars, InactivityWatchdog, KalshiCredentials, ENV_KEY_ID, ENV_KEY_PEM,
    KALSHI_WS_HOST, KALSHI_WS_PORT, WS_INACTIVITY_BOUND_S,
};
use serde_json::value::RawValue;
use serde_json::json;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream, UnixStream};

fn raw_msg(s: &str) -> Box<RawValue> {
    RawValue::from_string(s.to_owned()).unwrap()
}

fn nba_frame(id: &str, created_ts: Option<f64>) -> String {
    let mut obj = json!({
        "id": id,
        "market_ticker": "KXMVECROSSCATEGORY-TEST",
        "mve_selected_legs": [
            {"event_ticker": "KXNBAPTS-26DEC30LALBOS", "market_ticker": "KXNBAPTS-26DEC30LALBOS-LAL-20", "side": "yes"},
            {"event_ticker": "KXNBAPTS-26DEC30NYKMIA", "market_ticker": "KXNBAPTS-26DEC30NYKMIA-NYK-15", "side": "no"}
        ],
        "target_cost_dollars": 15.0
    });
    if let Some(ts) = created_ts {
        obj.as_object_mut().unwrap().insert("created_ts".to_owned(), json!(ts));
    }
    json!({"type": "rfq_created", "msg": obj}).to_string()
}

#[test]
fn test_parse_venue_created_ts_formats() {
    assert_eq!(parse_venue_created_ts(&json!({"created_ts": 1000.5})), Some(1000.5));
    assert_eq!(parse_venue_created_ts(&json!({"created_time": 2000})), Some(2000.0));
    assert_eq!(parse_venue_created_ts(&json!({"created_ts": 10, "created_time": 20})), Some(10.0));
    assert_eq!(parse_venue_created_ts(&json!({"created_ts": null, "created_time": 20})), Some(20.0));
    assert_eq!(parse_venue_created_ts(&json!({"created_ts": true})), None);
    assert_eq!(parse_venue_created_ts(&json!({"created_ts": ""})), None);
    let iso_z = parse_venue_created_ts(&json!({"created_ts": "2026-12-30T22:00:00Z"})).unwrap();
    let iso_off = parse_venue_created_ts(&json!({"created_ts": "2026-12-30T17:00:00-05:00"})).unwrap();
    let iso_naive = parse_venue_created_ts(&json!({"created_ts": "2026-12-30T22:00:00"})).unwrap();
    assert!((iso_z - iso_off).abs() < 1e-6);
    assert!((iso_z - iso_naive).abs() < 1e-6);
    assert_eq!(parse_venue_created_ts(&json!({"created_ts": "not-a-date"})), None);
    assert_eq!(parse_venue_created_ts(&json!([1, 2, 3])), None);
}

#[test]
fn test_queue_ordering_live_preempts_snapshot_and_newest_first() {
    let mut q = BoundedNewestQueue::new(10);
    let push = |q: &mut BoundedNewestQueue, id: &str, created: f64, is_snap: bool| {
        q.push(QueueEntry {
            rfq_id: id.to_owned(),
            receipt_ts: 100.0,
            created_ts: Some(created),
            recv_mono_ns: 1_000,
            screened_mono_ns: 1_000,
            is_connect_snapshot: is_snap,
            raw_msg: raw_msg("{}"),
        });
    };

    push(&mut q, "snap_old", 90.0, true);
    push(&mut q, "snap_new", 99.0, true);
    push(&mut q, "live_old", 100.0, false);
    push(&mut q, "live_new", 105.0, false);

    assert_eq!(q.pop_newest().unwrap().rfq_id, "live_new");
    assert_eq!(q.pop_newest().unwrap().rfq_id, "live_old");
    assert_eq!(q.pop_newest().unwrap().rfq_id, "snap_new");
    assert_eq!(q.pop_newest().unwrap().rfq_id, "snap_old");
    assert!(q.pop_newest().is_none());
}

#[test]
fn test_saturation_evicts_oldest() {
    let mut cfg = IntakeConfig::default();
    cfg.queue_cap = 3;
    let mut p = IntakePipeline::new(cfg, 1000.0, 0.0);

    // Enqueue 4 fresh entries; the oldest (created_ts = 1001.0) must be evicted.
    for (id, cts) in [("r1", 1001.0), ("r2", 1002.0), ("r3", 1003.0), ("r4", 1004.0)] {
        let res = p.ingest_raw(&nba_frame(id, Some(cts)), 1005.0, 5_000_000_000, || 5_000_000_100);
        assert!(res.enqueued);
    }

    assert_eq!(p.queue.len(), 3);
    assert_eq!(p.queue.peak_depth, 3);
    let drops = p.drops.drain_batch(10);
    assert_eq!(drops.len(), 1);
    assert_eq!(drops[0].rfq_id, "r1");
    assert_eq!(drops[0].reason, REASON_STALE_AT_INTAKE);
    assert_eq!(drops[0].drop_stage, "queue");

    assert_eq!(p.pop_for_dispatch(1005.1, 5_100_000_000).unwrap().rfq_id, "r4");
    assert_eq!(p.pop_for_dispatch(1005.1, 5_100_000_000).unwrap().rfq_id, "r3");
    assert_eq!(p.pop_for_dispatch(1005.1, 5_100_000_000).unwrap().rfq_id, "r2");
}

#[test]
fn test_dedup_and_tombstone_at_intake_queue_and_active() {
    let mut p = IntakePipeline::new(IntakeConfig::default(), 1000.0, 0.0);

    // First sight admitted.
    assert!(p.ingest_raw(&nba_frame("id-1", Some(1000.0)), 1001.0, 1_000_000_000, || 1_000_000_100).enqueued);
    // Duplicate dropped with DUPLICATE_AT_INTAKE.
    assert!(!p.ingest_raw(&nba_frame("id-1", Some(1000.5)), 1001.1, 1_100_000_000, || 1_100_000_100).enqueued);

    // Delete queued id-1 -> evicted from queue with RFQ_DELETED_EVICTED (drop_stage: "queue").
    let del1 = json!({"type": "rfq_deleted", "msg": {"id": "id-1"}}).to_string();
    let res_del1 = p.ingest_raw(&del1, 1001.2, 1_200_000_000, || 1_200_000_100);
    assert!(res_del1.lifecycle.is_none());
    assert!(p.queue.is_empty());

    // Delete unknown id-2 first (tombstone), then create id-2 -> dropped at intake.
    let del2 = json!({"type": "rfq_deleted", "msg": {"id": "id-2"}}).to_string();
    assert!(p.ingest_raw(&del2, 1001.3, 1_300_000_000, || 1_300_000_100).lifecycle.is_none());
    assert!(!p.ingest_raw(&nba_frame("id-2", Some(1001.0)), 1001.4, 1_400_000_000, || 1_400_000_100).enqueued);

    // Dispatch id-3, then send rfq_deleted -> forwarded immediately to lifecycle.sock.
    assert!(p.ingest_raw(&nba_frame("id-3", Some(1001.0)), 1001.5, 1_500_000_000, || 1_500_000_100).enqueued);
    let disp = p.pop_for_dispatch(1001.6, 1_600_000_000).unwrap();
    assert_eq!(disp.rfq_id, "id-3");
    let del3 = json!({"type": "rfq_deleted", "msg": {"id": "id-3", "extra": 42}}).to_string();
    let res_del3 = p.ingest_raw(&del3, 1001.7, 1_700_000_000, || 1_700_000_100);
    let lc = res_del3.lifecycle.expect("active rfq_deleted must forward to lifecycle");
    assert_eq!(lc.env_type, "rfq_deleted");
    assert_eq!(lc.rfq_id.as_deref(), Some("id-3"));
    assert!(lc.msg.get().contains("\"extra\":42"));

    let drops = p.drops.drain_batch(10);
    assert_eq!(drops.len(), 3);
    assert_eq!((drops[0].rfq_id.as_str(), drops[0].reason.as_str()), ("id-1", REASON_DUPLICATE_AT_INTAKE));
    assert_eq!((drops[1].rfq_id.as_str(), drops[1].reason.as_str(), drops[1].drop_stage.as_str()), ("id-1", REASON_RFQ_DELETED_EVICTED, "queue"));
    assert_eq!((drops[2].rfq_id.as_str(), drops[2].reason.as_str(), drops[2].drop_stage.as_str()), ("id-2", REASON_RFQ_DELETED_EVICTED, "intake"));
}

#[test]
fn test_freshness_venue_age_offset_and_receipt_fallback_and_pop_recheck() {
    let mut p = IntakePipeline::new(IntakeConfig::default(), 1000.0, 2.0); // server ahead by +2s

    // created_ts = 986.0, receipt_ts = 1000.0, offset = +2.0 => venue_age = 16.0 > 15.0 -> stale at intake.
    assert!(!p.ingest_raw(&nba_frame("stale-offset", Some(986.0)), 1000.0, 1_000_000_000, || 1_000_000_100).enqueued);

    // Missing created_ts => receipt_fallback passes intake (age 0.0), then fails pop re-check when queue_wait > 1.0s.
    assert!(p.ingest_raw(&nba_frame("no-cts", None), 1000.0, 1_000_000_000, || 1_000_000_100).enqueued);
    // Also enqueue a fresh item that survives so pop skips stale "no-cts" without losing the credit.
    assert!(p.ingest_raw(&nba_frame("fresh-ok", Some(1001.0)), 1001.2, 2_200_000_000, || 2_200_000_100).enqueued);

    // Pop at 2.5s mono: fresh-ok waited 0.3s (OK); no-cts waited 1.5s (> 1.0s, dropped with receipt_fallback).
    // Wait: both are Live, so fresh-ok (1001.0) pops before no-cts (sort key receipt_ts 1000.0).
    let d1 = p.pop_for_dispatch(1001.5, 2_500_000_000).unwrap();
    assert_eq!(d1.rfq_id, "fresh-ok");
    assert!(p.pop_for_dispatch(1001.5, 2_500_000_000).is_none());

    let drops = p.drops.drain_batch(10);
    assert_eq!(drops.len(), 2);
    assert_eq!(drops[0].rfq_id, "stale-offset");
    assert_eq!(drops[0].basis, "venue_created_ts");
    assert!((drops[0].venue_age_s - 16.0).abs() < 1e-6);

    assert_eq!(drops[1].rfq_id, "no-cts");
    assert_eq!(drops[1].reason, REASON_STALE_AT_INTAKE);
    assert_eq!(drops[1].drop_stage, "pop");
    assert_eq!(drops[1].basis, "receipt_fallback");
    assert!((drops[1].queue_wait_s - 1.5).abs() < 1e-6);
}

#[test]
fn test_screen_precedence_and_verbatim_forwarding() {
    let mut p = IntakePipeline::new(IntakeConfig::default(), 1000.0, 0.0);

    // 1. Completely unparseable JSON -> count-only (no drop record).
    p.ingest_raw("{not valid json", 1000.0, 1_000, || 1_100);
    assert_eq!(p.counters.unparsed_count_only, 1);
    assert_eq!(p.drops.len(), 0);

    // 2. Valid JSON object but missing rfq_id -> count-only.
    p.ingest_raw(r#"{"type":"rfq_created","msg":{"mve_selected_legs":[]}}"#, 1000.0, 2_000, || 2_100);
    assert_eq!(p.counters.unparsed_count_only, 2);
    assert_eq!(p.drops.len(), 0);

    // 3. rfq_id present, legs not an array -> UNPARSED_AT_INTAKE drop record emitted.
    p.ingest_raw(r#"{"type":"rfq_created","msg":{"id":"bad-legs","created_ts":1000,"mve_selected_legs":"oops"}}"#, 1000.0, 3_000, || 3_100);

    // 4. Non-NBA leg -> S2_ABSTAIN_NOT_NBA.
    let non_nba = json!({
        "type": "rfq_created",
        "msg": {
            "id": "nfl-1",
            "created_ts": 1000.0,
            "mve_selected_legs": [
                {"event_ticker": "KXNBAPTS-26DEC30LALBOS", "market_ticker": "A", "side": "yes"},
                {"event_ticker": "KXNFLPTS-26DEC30KCBAL", "market_ticker": "B", "side": "yes"}
            ]
        }
    }).to_string();
    assert!(!p.ingest_raw(&non_nba, 1000.0, 4_000, || 4_100).enqueued);

    // 5. Empty legs -> S2_ABSTAIN_NOT_NBA (matches runner.py / s2_runner.py:1522).
    let empty_legs = json!({
        "type": "rfq_created",
        "msg": {"id": "empty-1", "created_ts": 1000.0, "mve_selected_legs": []}
    }).to_string();
    assert!(!p.ingest_raw(&empty_legs, 1000.0, 5_000, || 5_100).enqueued);

    // 6. Stale takes precedence over non-NBA (pipeline step 4 before step 5).
    let stale_nfl = json!({
        "type": "rfq_created",
        "msg": {
            "id": "stale-nfl",
            "created_ts": 900.0,
            "mve_selected_legs": [{"event_ticker": "KXNFLPTS-1", "market_ticker": "A", "side": "yes"}]
        }
    }).to_string();
    assert!(!p.ingest_raw(&stale_nfl, 1000.0, 6_000, || 6_100).enqueued);

    // 7. quote_created counted & dropped silently; quote_accepted forwarded verbatim.
    p.ingest_raw(r#"{"type":"quote_created","msg":{"id":"q1"}}"#, 1000.0, 7_000, || 7_100);
    assert_eq!(p.counters.quote_created_dropped, 1);

    let qa_raw = r#"{"type":"quote_accepted","msg":{"id":"q2","yes_bid_dollars":"0.2500","keep_order":1,"z":2}}"#;
    let qa_res = p.ingest_raw(qa_raw, 1000.0, 8_000, || 8_100);
    let lc = qa_res.lifecycle.unwrap();
    assert_eq!(lc.env_type, "quote_accepted");
    assert_eq!(lc.msg.get(), r#"{"id":"q2","yes_bid_dollars":"0.2500","keep_order":1,"z":2}"#);

    let drops = p.drops.drain_batch(10);
    assert_eq!(drops.len(), 4);
    assert_eq!((drops[0].rfq_id.as_str(), drops[0].reason.as_str()), ("bad-legs", REASON_UNPARSED_AT_INTAKE));
    assert_eq!((drops[1].rfq_id.as_str(), drops[1].reason.as_str()), ("nfl-1", REASON_NOT_NBA));
    assert_eq!((drops[2].rfq_id.as_str(), drops[2].reason.as_str()), ("empty-1", REASON_NOT_NBA));
    assert_eq!((drops[3].rfq_id.as_str(), drops[3].reason.as_str()), ("stale-nfl", REASON_STALE_AT_INTAKE));
}

#[test]
fn test_drops_ring_overflow_never_blocks() {
    let mut ring = DropsRing::new(2);
    let rec = |id: &str| DropRecord {
        rfq_id: id.to_owned(),
        receipt_ts: 1.0,
        created_ts: Some(1.0),
        reason: REASON_STALE_AT_INTAKE.to_owned(),
        venue_age_s: 20.0,
        queue_wait_s: 0.0,
        drop_stage: "intake".to_owned(),
        basis: "venue_created_ts".to_owned(),
    };
    assert!(ring.push(rec("a")));
    assert!(ring.push(rec("b")));
    assert!(!ring.push(rec("c")));
    assert_eq!(ring.overflowed, 1);
    assert_eq!(ring.enqueued, 2);
    assert_eq!(ring.len(), 2);
}

#[tokio::test]
async fn test_framing_round_trip() {
    let (mut a, mut b) = UnixStream::pair().unwrap();
    let payload = json!({"type": "credit", "n": 3, "rfq_id": "abc"});
    write_json_frame(&mut a, &payload).await.unwrap();
    drop(a);

    let bytes = read_frame(&mut b).await.unwrap().unwrap();
    assert!(bytes.ends_with(b"\n"));
    let decoded: serde_json::Value = serde_json::from_slice(&bytes).unwrap();
    assert_eq!(decoded, payload);
    assert!(read_frame(&mut b).await.unwrap().is_none());
}

#[tokio::test]
async fn test_drop_batching_64_and_100ms() {
    let tmp = PathBuf::from(format!(".test-batch-{}", std::process::id()));
    let _ = std::fs::remove_dir_all(&tmp);
    let pipeline = Arc::new(Mutex::new(IntakePipeline::new(IntakeConfig::default(), 1000.0, 0.0)));
    let ipc = IpcServers::start(&tmp, Arc::clone(&pipeline)).unwrap();
    let paths = LanePaths::in_dir(&tmp);

    let mut drops_client = UnixStream::connect(&paths.drops).await.unwrap();
    tokio::time::sleep(Duration::from_millis(20)).await;

    // 1. Push exactly 64 drops and notify -> must flush promptly (< 80 ms, before 100 ms tick).
    {
        let mut p = pipeline.lock().unwrap();
        for i in 0..64 {
            p.ingest_raw(&nba_frame(&format!("stale-{i}"), Some(900.0)), 1000.0, 1_000, || 1_100);
        }
    }
    let t0 = Instant::now();
    ipc.drops_notify.notify_one();
    let frame = tokio::time::timeout(Duration::from_millis(90), read_frame(&mut drops_client))
        .await
        .expect("64-record batch should flush immediately")
        .unwrap()
        .unwrap();
    let env: DropsEnvelope = serde_json::from_slice(&frame).unwrap();
    assert_eq!(env.env_type, "drops");
    assert_eq!(env.drops.len(), 64);
    assert!(t0.elapsed() < Duration::from_millis(90));

    // 2. Push 3 drops WITHOUT waking batch threshold -> must flush on 100 ms interval.
    {
        let mut p = pipeline.lock().unwrap();
        for i in 64..67 {
            p.ingest_raw(&nba_frame(&format!("stale-{i}"), Some(900.0)), 1000.0, 1_000, || 1_100);
        }
    }
    let frame2 = tokio::time::timeout(Duration::from_millis(300), read_frame(&mut drops_client))
        .await
        .expect("partial batch should flush on 100 ms timer")
        .unwrap()
        .unwrap();
    let env2: DropsEnvelope = serde_json::from_slice(&frame2).unwrap();
    assert_eq!(env2.drops.len(), 3);

    ipc.shutdown().await;
    let _ = std::fs::remove_dir_all(&tmp);
}

#[tokio::test]
async fn test_broker_permit_fail_closed_on_missing_socket() {
    let client = BrokerPermitClient::new("/tmp/definitely-missing-s2-broker.sock");
    assert!(!client.acquire_ws_connect().await);
    assert_eq!(client.granted(), 0);
    assert_eq!(client.denied(), 1);
}

#[test]
fn test_ws_helpers_and_missing_env_error() {
    // Missing env error names variable.
    std::env::remove_var(ENV_KEY_ID);
    std::env::remove_var(ENV_KEY_PEM);
    let err = KalshiCredentials::from_env().err().unwrap().to_string();
    assert!(err.contains(ENV_KEY_ID));

    // Backoff delay bounds.
    for attempt in 0..8 {
        let d = backoff_delay(attempt);
        assert!(d >= Duration::from_millis(50));
        assert!(d <= Duration::from_secs_f64(37.6));
    }

    // Server Date offset.
    let off = parse_server_offset(Some("Wed, 30 Dec 2026 22:00:05 GMT"), 1798668000.0).unwrap();
    assert!((off - 5.0).abs() < 1e-3);
    assert!(parse_server_offset(None, 1798668000.0).is_none());
}

#[test]
fn test_proxy_url_parsing_and_no_proxy_matching() {
    // Standard host:port without userinfo.
    let p = parse_proxy_url("http://hatch-egress-proxy:3128").unwrap();
    assert_eq!(p.host, "hatch-egress-proxy");
    assert_eq!(p.port, 3128);
    assert_eq!(p.host_port(), "hatch-egress-proxy:3128");
    assert!(!p.has_auth());

    // Default port 80 and trailing slash.
    let p_def = parse_proxy_url("http://proxy.internal/").unwrap();
    assert_eq!(p_def.host, "proxy.internal");
    assert_eq!(p_def.port, 80);
    assert!(!p_def.has_auth());

    // With percent-encoded userinfo; Debug must never reveal secret/userinfo.
    let p_auth = parse_proxy_url("http://alice%40co:s%3Aecret%21@proxy.internal:8080").unwrap();
    assert_eq!(p_auth.host, "proxy.internal");
    assert_eq!(p_auth.port, 8080);
    assert!(p_auth.has_auth());
    let dbg = format!("{p_auth:?}");
    assert!(!dbg.contains("alice"));
    assert!(!dbg.contains("ecret"));
    assert!(!dbg.contains("Basic"));

    // Invalid scheme / port / host errors must not echo input or credentials.
    let bad_err = parse_proxy_url("https://secretuser:secretpass@bad.proxy:3128")
        .unwrap_err()
        .to_string();
    assert!(!bad_err.contains("secretuser"));
    assert!(!bad_err.contains("secretpass"));
    assert!(!bad_err.contains("bad.proxy"));
    assert!(parse_proxy_url("http://proxy:99999").is_err());
    assert!(parse_proxy_url("http://").is_err());
    assert!(parse_proxy_url("http://user:bad%ZZ@proxy:3128").is_err());

    // NO_PROXY matching rules.
    assert!(no_proxy_matches("external-api-ws.kalshi.com", KALSHI_WS_HOST));
    assert!(no_proxy_matches("localhost, .kalshi.com", KALSHI_WS_HOST));
    assert!(no_proxy_matches("kalshi.com:443", KALSHI_WS_HOST));
    assert!(no_proxy_matches("EXTERNAL-API-WS.KALSHI.COM", KALSHI_WS_HOST));
    assert!(no_proxy_matches("*", KALSHI_WS_HOST));
    assert!(!no_proxy_matches("notkalshi.com", KALSHI_WS_HOST));
    assert!(!no_proxy_matches("localhost,127.0.0.1", KALSHI_WS_HOST));
    assert!(!no_proxy_matches("", KALSHI_WS_HOST));

    // Env resolution precedence and NO_PROXY bypass.
    fn lookup<'a>(pairs: &'a [(&'a str, &'a str)]) -> impl Fn(&str) -> Option<String> + 'a {
        move |key: &str| {
            pairs
                .iter()
                .find(|(k, _)| *k == key)
                .map(|(_, v)| (*v).to_owned())
        }
    }
    let resolved = resolve_proxy_from_vars(
        lookup(&[
            ("HTTPS_PROXY", "http://primary:3128"),
            ("https_proxy", "http://lower:3128"),
            ("HTTP_PROXY", "http://http-proxy:3128"),
        ]),
        KALSHI_WS_HOST,
    )
    .unwrap()
    .unwrap();
    assert_eq!(resolved.host_port(), "primary:3128");

    let resolved_lower = resolve_proxy_from_vars(
        lookup(&[
            ("HTTPS_PROXY", ""),
            ("https_proxy", "http://lower:3129"),
            ("HTTP_PROXY", "http://http-proxy:3128"),
        ]),
        KALSHI_WS_HOST,
    )
    .unwrap()
    .unwrap();
    assert_eq!(resolved_lower.host_port(), "lower:3129");

    let resolved_http = resolve_proxy_from_vars(
        lookup(&[("http_proxy", "http://fallback:8080")]),
        KALSHI_WS_HOST,
    )
    .unwrap()
    .unwrap();
    assert_eq!(resolved_http.host_port(), "fallback:8080");

    let bypassed = resolve_proxy_from_vars(
        lookup(&[
            ("HTTPS_PROXY", "http://primary:3128"),
            ("NO_PROXY", "localhost,.kalshi.com"),
        ]),
        KALSHI_WS_HOST,
    )
    .unwrap();
    assert!(bypassed.is_none());

    let unset = resolve_proxy_from_vars(lookup(&[]), KALSHI_WS_HOST).unwrap();
    assert!(unset.is_none());
}

async fn read_http_head(stream: &mut TcpStream) -> String {
    let mut buf = Vec::new();
    let mut b = [0u8; 1];
    while !buf.ends_with(b"\r\n\r\n") {
        let n = stream.read(&mut b).await.unwrap();
        assert!(n > 0, "unexpected EOF reading request head");
        buf.push(b[0]);
    }
    String::from_utf8(buf).unwrap()
}

#[tokio::test]
async fn test_http_connect_handshake_200_auth_and_407() {
    use base64::engine::general_purpose::STANDARD as BASE64;
    use base64::Engine;

    // 1. 200 OK without Proxy-Authorization, verifying tunneled bytes stay intact.
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let addr = listener.local_addr().unwrap();
    let server = tokio::spawn(async move {
        let (mut sock, _) = listener.accept().await.unwrap();
        let req_head = read_http_head(&mut sock).await;
        sock.write_all(b"HTTP/1.1 200 Connection Established\r\n\r\nping")
            .await
            .unwrap();
        let mut echo = [0u8; 4];
        sock.read_exact(&mut echo).await.unwrap();
        (req_head, echo)
    });

    let proxy = parse_proxy_url(&format!("http://{addr}")).unwrap();
    let mut client = TcpStream::connect(addr).await.unwrap();
    http_connect_tunnel(&mut client, KALSHI_WS_HOST, KALSHI_WS_PORT, &proxy)
        .await
        .unwrap();
    let mut trailing = [0u8; 4];
    client.read_exact(&mut trailing).await.unwrap();
    assert_eq!(&trailing, b"ping");
    client.write_all(b"pong").await.unwrap();

    let (req_head, echo) = server.await.unwrap();
    assert!(req_head.starts_with("CONNECT external-api-ws.kalshi.com:443 HTTP/1.1\r\n"));
    assert!(req_head.contains("Host: external-api-ws.kalshi.com:443\r\n"));
    assert!(!req_head.to_ascii_lowercase().contains("proxy-authorization:"));
    assert_eq!(&echo, b"pong");

    // 2. 200 OK with percent-encoded userinfo -> Proxy-Authorization: Basic <base64(decoded)>.
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let addr = listener.local_addr().unwrap();
    let server = tokio::spawn(async move {
        let (mut sock, _) = listener.accept().await.unwrap();
        let req_head = read_http_head(&mut sock).await;
        sock.write_all(b"HTTP/1.1 200 Connection Established\r\n\r\n")
            .await
            .unwrap();
        req_head
    });

    let proxy = parse_proxy_url(&format!("http://alice%40co:p%3Ass@{addr}")).unwrap();
    let mut client = TcpStream::connect(addr).await.unwrap();
    http_connect_tunnel(&mut client, KALSHI_WS_HOST, KALSHI_WS_PORT, &proxy)
        .await
        .unwrap();
    let req_head = server.await.unwrap();
    let expected_b64 = BASE64.encode(b"alice@co:p:ss");
    assert!(req_head.contains(&format!("Proxy-Authorization: Basic {expected_b64}\r\n")));

    // 3. 407 Proxy Authentication Required -> rejected with status-only error (no secrets/reason/headers).
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let addr = listener.local_addr().unwrap();
    let server = tokio::spawn(async move {
        let (mut sock, _) = listener.accept().await.unwrap();
        let _req_head = read_http_head(&mut sock).await;
        sock.write_all(
            b"HTTP/1.1 407 Proxy Authentication Required\r\nProxy-Authenticate: Basic realm=\"secret-realm\"\r\n\r\n",
        )
        .await
        .unwrap();
    });

    let proxy = parse_proxy_url(&format!("http://secretuser:secretpass@{addr}")).unwrap();
    let mut client = TcpStream::connect(addr).await.unwrap();
    let err = http_connect_tunnel(&mut client, KALSHI_WS_HOST, KALSHI_WS_PORT, &proxy)
        .await
        .unwrap_err()
        .to_string();
    server.await.unwrap();
    assert!(err.contains("407"), "expected status 407 in error: {err}");
    assert!(err.contains(&addr.to_string()), "expected host:port in error: {err}");
    assert!(!err.contains("secretuser"));
    assert!(!err.contains("secretpass"));
    assert!(!err.contains("secret-realm"));
    assert!(!err.contains("Proxy Authentication Required"));
    assert!(!err.contains("Basic"));
}

#[test]
fn test_inactivity_watchdog_silent_connection_expires_inside_bound() {
    // A connection that goes silent must trip the watchdog at the bound,
    // with no frames arriving at all.
    let bound = Duration::from_millis(60);
    let wd = InactivityWatchdog::new(bound);
    let t0 = tokio::time::Instant::now();
    assert!(!wd.expired(t0 + Duration::from_millis(30)));
    std::thread::sleep(Duration::from_millis(80));
    assert!(wd.expired(tokio::time::Instant::now()));
    assert!(wd.bound() == bound);
}

#[test]
fn test_inactivity_watchdog_healthy_stream_never_expires() {
    // Frames arriving faster than the bound keep resetting the deadline:
    // a healthy stream must never trigger a self-reconnect.
    let bound = Duration::from_millis(60);
    let mut wd = InactivityWatchdog::new(bound);
    for _ in 0..10 {
        std::thread::sleep(Duration::from_millis(20));
        wd.note_activity();
        assert!(!wd.expired(tokio::time::Instant::now()));
    }
}

#[test]
fn test_inactivity_bound_constant_is_the_documented_30s() {
    assert_eq!(WS_INACTIVITY_BOUND_S, 30.0);
}

#[test]
fn test_stage_stamps_screened_and_dispatched_on_envelope() {
    // Stage 1 = t_screened - t_ws_recv; Stage 2 = t_dispatched - t_screened.
    let mut cfg = IntakeConfig::default();
    cfg.record_latencies = true;
    let mut p = IntakePipeline::new(cfg, 1000.0, 0.0);
    let res = p.ingest_raw(
        &nba_frame("stamp-1", Some(1000.5)),
        1000.5,
        2_000_000_000,
        || 2_003_000_000, // screened 3 ms after recv
    );
    assert!(res.enqueued);
    let env = p.pop_for_dispatch(1000.6, 2_203_000_000).unwrap();
    assert_eq!(env.recv_mono_ns, 2_000_000_000);
    assert_eq!(env.screened_mono_ns, 2_003_000_000);
    assert_eq!(env.dispatched_mono_ns, 2_203_000_000);
    // Stage 1 recorded 3 ms; Stage 2 recorded 200 ms (dispatch - screened),
    // NOT 203 ms (dispatch - recv).
    assert_eq!(p.stage1_ns, vec![3_000_000]);
    assert_eq!(p.queue_wait_ns, vec![200_000_000]);
    assert_eq!(p.queue_wait_live_ns, vec![200_000_000]);
    // Live-mode metrics surface carries the same shapes as replay mode.
    let m = p.latency_metrics_json();
    assert_eq!(m["stage1_ms"]["count"], 1);
    assert_eq!(m["queue_wait_dispatched_ms"]["count"], 1);
    assert_eq!(m["queue_wait_live_ms"]["count"], 1);
    assert_eq!(m["ws_connects"], 0);
    p.on_ws_connect(1001.0, Some(0.0));
    p.note_inactivity_reconnect();
    let m = p.latency_metrics_json();
    assert_eq!(m["ws_connects"], 1);
    assert_eq!(m["inactivity_reconnects"], 1);
}
