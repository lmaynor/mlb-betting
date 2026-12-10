/**
 * Home-page rescue check for signed-in users with an unconsumed contest intent.
 *
 * Closes the edge case where Clerk's Account Portal routes an already-signed-in
 * user to the instance Home URL (/) instead of ?redirect_url=/auth/handoff.
 */
import { NextRequest, NextResponse } from 'next/server'
import { auth } from '@clerk/nextjs/server'
import { AUTH_DISABLED } from '@/lib/auth-mode'
import { readVerifiedIntent } from '@/lib/auth/intent'

export const dynamic = 'force-dynamic'

export async function GET(req: NextRequest) {
  if (AUTH_DISABLED) {
    return NextResponse.json({ redirect: null })
  }
  const intent = readVerifiedIntent(req)
  if (!intent || intent.target !== 'contest') {
    return NextResponse.json({ redirect: null })
  }
  const { userId } = await auth()
  return NextResponse.json({ redirect: userId ? '/auth/handoff' : null })
}
