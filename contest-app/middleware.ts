/**
 * No edge auth runs on this domain; the bridge session cookie is checked server-side per request (lib/auth.ts), so
 * middleware has nothing to gate.
 */
import { NextResponse } from 'next/server'

export default function middleware() {
  return NextResponse.next()
}

export const config = {
  matcher: [
    '/((?!_next|[^?]*\\.(?:html?|css|js(?!on)|jpe?g|webp|png|gif|svg|ttf|woff2?|ico|csv|docx?|xlsx?|zip|webmanifest)).*)',
    '/(api|trpc)(.*)',
  ],
}
