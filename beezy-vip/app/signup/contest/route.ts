import { NextRequest, NextResponse } from 'next/server'
import { AUTH_DISABLED } from '@/lib/auth-mode'
import { contestAppUrl, contestEnabled } from '@/lib/contest/flag'

export const dynamic = 'force-dynamic'

export async function GET(req: NextRequest) {
  if (AUTH_DISABLED || !contestEnabled()) {
    return NextResponse.redirect(new URL('/signup', req.nextUrl.origin), 302)
  }
  const appRoot = contestAppUrl() || 'https://contest.beezy.fyi'
  const dest = new URL('/', appRoot)
  const code = (req.nextUrl.searchParams.get('code') ?? '').trim()
  if (code) dest.searchParams.set('code', code)
  return NextResponse.redirect(dest, 302)
}
