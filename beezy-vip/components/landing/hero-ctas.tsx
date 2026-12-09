'use client'

import Link from 'next/link'
import { useUser } from '@clerk/nextjs'

function SignedOutHeroCtas() {
  return (
    <>
      <Link href="/signup" className="btn btn-primary">Create account</Link>
      <Link href="/picks" className="btn btn-ghost">Today&apos;s picks</Link>
    </>
  )
}

function SignedInHeroCtas() {
  return (
    <>
      <Link href="/picks" className="btn btn-primary">Today&apos;s picks</Link>
      <Link href="/dashboard" className="btn btn-ghost">Your dashboard</Link>
    </>
  )
}

function ClerkHeroCtas({ likelySignedIn = false }: { likelySignedIn?: boolean }) {
  const { isLoaded, isSignedIn } = useUser()
  if (!isLoaded && likelySignedIn) {
    return <div className="h-[40px] w-[280px]" aria-hidden />
  }
  return isSignedIn ? <SignedInHeroCtas /> : <SignedOutHeroCtas />
}

/** `authDisabled` (lib/auth-mode.ts) renders the signed-out CTAs with no Clerk components, so it works without a ClerkProvider. */
export function HeroCtas({ authDisabled = false, likelySignedIn = false }: { authDisabled?: boolean; likelySignedIn?: boolean }) {
  return (
    <div className="mb-3.5 flex flex-wrap gap-2.5">
      {authDisabled ? <SignedOutHeroCtas /> : <ClerkHeroCtas likelySignedIn={likelySignedIn} />}
    </div>
  )
}
