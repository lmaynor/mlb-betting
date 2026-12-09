/**
 * TEMPORARY: remove after the Dec 10 phone verification matrix.
 *
 * Server-side auth telemetry for /auth/entry, /auth/handoff, and /api/contest-bridge/mint
 * to observe __session, __client_uat, Clerk auth reason, mint path, and latency on real devices.
 */
export function authTelemetry(fields: Record<string, unknown>): void {
  if (process.env.AUTH_TELEMETRY !== '1') return
  console.info('[auth-telemetry]', JSON.stringify({ ts: new Date().toISOString(), ...fields }))
}
