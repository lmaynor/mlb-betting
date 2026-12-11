/**
 * Public invite-code check for the entry gate before sign-in/sign-up.
 * Validates the code against the contest service (API-key authenticated, rate-limited) without consuming it.
 */
import { NextResponse } from 'next/server'
import { checkInviteCode } from '@/lib/contest/backend'

export const dynamic = 'force-dynamic'
type Ctx = { params: Promise<{ slug: string }> }

const isExplicitlyOff = () => {
  const raw = (process.env.CONTEST_ENABLED ?? '').trim().toLowerCase()
  return raw === '0' || raw === 'false' || raw === 'off' || raw === 'no'
}

export async function POST(req: Request, { params }: Ctx) {
  if (isExplicitlyOff()) return NextResponse.json({ error: { code: 'OFF', message: 'the contest is not enabled' } }, { status: 404 })
  const { slug } = await params
  const body = await req.json().catch(() => null)
  if (!body || typeof body !== 'object') {
    return NextResponse.json({ error: { code: 'BAD_REQUEST', message: 'a JSON object body is required' } }, { status: 400 })
  }
  const r = await checkInviteCode(slug, String((body as { code?: unknown }).code ?? ''))
  return NextResponse.json(r.body, { status: r.status, headers: { 'Cache-Control': 'no-store' } })
}
