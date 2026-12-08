/**
 * The contest sign-in bridge starts here. A signed-in beezy.fyi player heading for the standalone contest app lands on this
 * route; it verifies the Clerk session itself, asks the contest backend to mint a one-time code bound to that user, and
 * redirects to the app's /auth/callback with the code. Signed out, it bounces through /login and comes back (the login page
 * honors a same-site redirect_url). The app exchanges the code for its own 60-day session cookie; Clerk never runs there.
 */
import { NextResponse } from 'next/server'
import { auth, currentUser } from '@clerk/nextjs/server'
import { contestRoles } from '@/lib/contest/access'
import { mintBridgeCode } from '@/lib/contest/backend'
import { contestAppUrl, contestEnabled } from '@/lib/contest/flag'

export const dynamic = 'force-dynamic'

export async function GET(req: Request) {
  if (!contestEnabled()) return new NextResponse('not found', { status: 404 })
  const url = new URL(req.url)
  const invite = (url.searchParams.get('code') ?? '').trim()
  const appUrl = contestAppUrl() || 'https://contest.beezy.fyi'
  const { userId } = await auth()
  if (!userId) {
    const back = `/api/contest-bridge/start${invite ? `?code=${encodeURIComponent(invite)}` : ''}`
    return NextResponse.redirect(new URL(`/login?redirect_url=${encodeURIComponent(back)}`, url.origin))
  }
  const u = await currentUser()
  const profile = {
    suggestedName: (u?.username || u?.firstName || '').slice(0, 20),
    emailVerified: u?.primaryEmailAddress?.verification?.status === 'verified',
    roles: contestRoles(u?.privateMetadata),
  }
  const r = await mintBridgeCode(userId, profile)
  const code = (r.body as { code?: unknown })?.code
  if (r.status !== 200 || typeof code !== 'string' || !code) {
    return new NextResponse('The contest sign-in could not be started. Go back and try again in a minute.', { status: 502 })
  }
  const cb = new URL('/auth/callback', appUrl)
  cb.searchParams.set('code', code)
  if (invite) cb.searchParams.set('invite', invite)
  return NextResponse.redirect(cb)
}
