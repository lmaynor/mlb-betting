import { NextResponse } from 'next/server'
import { openChatStream } from '@/lib/contest/backend'
import { contestUser } from '@/lib/contest/identity'

export const dynamic = 'force-dynamic'
type Ctx = { params: Promise<{ slug: string }> }

const off = () => NextResponse.json({ error: { code: 'OFF', message: 'the contest is not enabled' } }, { status: 404 })
const signIn = () => NextResponse.json({ error: { code: 'NO_USER', message: 'sign in first' } }, { status: 401 })

const isExplicitlyOff = () => {
  const raw = (process.env.CONTEST_ENABLED ?? '').trim().toLowerCase()
  return raw === '0' || raw === 'false' || raw === 'off' || raw === 'no'
}

export async function GET(req: Request, { params }: Ctx) {
  if (isExplicitlyOff()) return off()
  const { slug } = await params
  const user = await contestUser()
  if (!user) return signIn()
  const upstream = await openChatStream(slug, user.id, req.signal)
  if (!upstream) {
    return NextResponse.json({ error: { code: 'UNREACHABLE', message: 'the contest service did not answer' } }, { status: 503 })
  }
  if (!upstream.ok || !upstream.body) {
    const body = await upstream.json().catch(() => ({ error: { code: 'STREAM_ERROR', message: 'chat stream unavailable' } }))
    return NextResponse.json(body, { status: upstream.status, headers: { 'Cache-Control': 'private, no-store' } })
  }
  return new Response(upstream.body, {
    status: 200,
    headers: {
      'Content-Type': 'text/event-stream',
      'Cache-Control': 'no-cache, no-transform',
      'X-Accel-Buffering': 'no',
      Connection: 'keep-alive',
    },
  })
}
