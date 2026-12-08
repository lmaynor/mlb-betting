import { clerkMiddleware } from '@clerk/nextjs/server'
import { NextResponse } from 'next/server'
import type { NextFetchEvent, NextRequest } from 'next/server'
import { AUTH_DISABLED } from '@/lib/auth-mode'
import { clerkSatelliteConfig } from '@/lib/clerk-config'

export const runtime = 'nodejs'

const sat = clerkSatelliteConfig()

const handler = clerkMiddleware(
  async () => NextResponse.next(),
  sat.isSatellite
    ? {
        isSatellite: true,
        domain: sat.domain,
        signInUrl: sat.signInUrl,
        signUpUrl: sat.signUpUrl,
      }
    : undefined,
)

export default function middleware(req: NextRequest, event: NextFetchEvent) {
  if (AUTH_DISABLED) return NextResponse.next()
  return handler(req, event)
}

export const config = {
  matcher: [
    '/((?!_next|[^?]*\\.(?:html?|css|js(?!on)|jpe?g|webp|png|gif|svg|ttf|woff2?|ico|csv|docx?|xlsx?|zip|webmanifest)).*)',
    '/(api|trpc)(.*)',
  ],
}
