export const dynamic = 'force-dynamic'

import type { Metadata } from 'next'
import { SignUp } from '@clerk/nextjs'
import { AUTH_DISABLED } from '@/lib/auth-mode'
import { checkInviteCode } from '@/lib/contest/backend'
import { contestEnabled } from '@/lib/contest/flag'
import { DISCORD_URL } from '@/lib/links'

export const metadata: Metadata = { title: 'Create your account' }

function readCode(raw: string | string[] | undefined): string {
  const v = Array.isArray(raw) ? raw[0] : raw
  return (v ?? '').trim()
}

async function isInviteValid(code: string): Promise<boolean> {
  if (AUTH_DISABLED || !contestEnabled() || !code) return false
  const slug = (process.env.CONTEST_SLUG ?? '').trim()
  if (!slug) return false
  try {
    const res = await checkInviteCode(slug, code)
    return res.status === 200 && res.body?.valid === true
  } catch {
    return false
  }
}

export default async function ContestSignupPage({
  searchParams,
}: {
  searchParams?: Promise<Record<string, string | string[] | undefined>>
} = {}) {
  const code = readCode((await searchParams)?.code)
  const valid = await isInviteValid(code)

  if (valid) {
    const bridgeStart = `/api/contest-bridge/start?code=${encodeURIComponent(code)}`
    const loginUrl = `/login?redirect_url=${encodeURIComponent(bridgeStart)}`
    return (
      <div className="flex min-h-[60vh] items-center justify-center px-4 py-12">
        <div className="grid w-full max-w-[400px] justify-items-center gap-4 text-center">
          <h1 className="text-title-2-bold text-text-primary">Create your account</h1>
          <p className="text-body-2-regular text-text-secondary">
            Your invite code unlocks your $5,000 contest entry.
          </p>
          <SignUp routing="hash" signInUrl={loginUrl} fallbackRedirectUrl={bridgeStart} />
          <p className="text-body-2-regular text-text-secondary">
            Already have a beezy.fyi account?{' '}
            <a href={bridgeStart} className="font-medium text-text-primary underline underline-offset-4">
              Sign in and continue to the contest
            </a>
          </p>
        </div>
      </div>
    )
  }

  return (
    <div className="flex min-h-[60vh] items-center justify-center px-4 py-12">
      <div className="grid w-full max-w-[400px] justify-items-center gap-4 text-center">
        <h1 className="text-title-2-bold text-text-primary">Contest entry is invite-only</h1>
        <p className="text-body-2-regular text-text-secondary">
          {code
            ? 'That invite code is invalid or already used up. A valid invite code is the only way into the contest. If you do not have one, you can still make a beezy.fyi account: sign-up is open to everyone, and the free community lives in our Discord.'
            : 'A valid invite code is the only way into the contest. If you do not have one, you can still make a beezy.fyi account: sign-up is open to everyone, and the free community lives in our Discord.'}
        </p>
        <a href="/signup" className="btn btn-primary w-full">
          Create an account
        </a>
        <a href={DISCORD_URL} target="_blank" rel="noopener noreferrer" className="btn btn-ghost w-full">
          Join the Discord
        </a>
      </div>
    </div>
  )
}
