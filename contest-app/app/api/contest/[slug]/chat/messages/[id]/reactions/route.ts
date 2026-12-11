import { NextResponse } from 'next/server'
import { toggleChatReaction } from '@/lib/contest/backend'
import { contestUser } from '@/lib/contest/identity'

export const dynamic = 'force-dynamic'
type Ctx = { params: Promise<{ slug: string; id: string }> }

const off = () => NextResponse.json({ error: { code: 'OFF', message: 'the contest is not enabled' } }, { status: 404 })
const signIn = () => NextResponse.json({ error: { code: 'NO_USER', message: 'sign in first' } }, { status: 401 })

const isExplicitlyOff = () => {
  const raw = (process.env.CONTEST_ENABLED ?? '').trim().toLowerCase()
  return raw === '0' || raw === 'false' || raw === 'off' || raw === 'no'
}

export async function POST(req: Request, { params }: Ctx) {
  if (isExplicitlyOff()) return off()
  const { slug, id } = await params
  const user = await contestUser()
  if (!user) return signIn()
  const body = await req.json().catch(() => null)
  if (!body || typeof body !== 'object') {
    return NextResponse.json({ error: { code: 'BAD_REQUEST', message: 'a JSON object body is required' } }, { status: 400 })
  }
  const r = await toggleChatReaction(slug, user.id, id, body)
  return NextResponse.json(r.body, { status: r.status, headers: { 'Cache-Control': 'private, no-store' } })
}
