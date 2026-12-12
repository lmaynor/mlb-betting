export const dynamic = 'force-dynamic'

import type { Metadata } from 'next'
import { SignUp } from '@clerk/nextjs'
import { AUTH_DISABLED } from '@/lib/auth-mode'
import { validReturnTo } from '@/lib/auth/intent'

export const metadata: Metadata = { title: 'Join beezy.fyi' }

/**
 * OPS-204: the on-site embedded sign-up, mirror of /sign-in. /signup and
 * /auth/entry redirect a fully signed-out site user here with the validated
 * return_to; contest crossings keep the Account Portal / /auth/handoff path.
 */
export default async function SignUpPage({
  searchParams,
}: {
  searchParams?: Promise<Record<string, string | string[] | undefined>>
} = {}) {
  const sp = await searchParams
  const raw = sp?.return_to
  const returnTo = validReturnTo(Array.isArray(raw) ? raw[0] : raw) ?? '/'
  return (
    <div className="flex min-h-[60vh] items-center justify-center px-4 py-12">
      <div className="grid w-full max-w-[400px] justify-items-center gap-4">
        <h1 className="text-title-2-bold text-text-primary">Create your account</h1>
        {/* The Clerk form only exists when Clerk is on (never under AUTH_DISABLED, which has no ClerkProvider). */}
        {!AUTH_DISABLED && (
          <SignUp routing="hash" signInUrl="/login" fallbackRedirectUrl={returnTo} />
        )}
      </div>
    </div>
  )
}
