'use client'

import Link from 'next/link'
import { useUser } from '@clerk/nextjs'

function SignedOutFooterAccountBlock() {
  return (
    <>
      <div className="ui-heading mb-2 text-mini text-text-secondary">Free accounts</div>
      <p className="times mb-3 text-body-2-regular text-text-secondary">
        Create a free account while picks and tools are open to everyone. Paid plans are coming later.
      </p>
      <Link href="/signup" className="btn btn-primary">
        Create an account
      </Link>
    </>
  )
}

function SignedInFooterAccountBlock() {
  return (
    <>
      <div className="ui-heading mb-2 text-mini text-text-secondary">Your account</div>
      <Link href="/dashboard" className="btn btn-primary">
        Open your dashboard
      </Link>
    </>
  )
}

function ClerkFooterAccountBlock({ likelySignedIn = false }: { likelySignedIn?: boolean }) {
  const { isLoaded, isSignedIn } = useUser()
  if (!isLoaded && likelySignedIn) {
    return <div className="h-[64px]" aria-hidden />
  }
  return isSignedIn ? <SignedInFooterAccountBlock /> : <SignedOutFooterAccountBlock />
}

/** `authDisabled` (lib/auth-mode.ts) renders the signed-out block with no Clerk components, so it works without a ClerkProvider. */
export function FooterAccountBlock({ authDisabled = false, likelySignedIn = false }: { authDisabled?: boolean; likelySignedIn?: boolean }) {
  return (
    <div className="mt-6 max-w-[320px]">
      {authDisabled ? <SignedOutFooterAccountBlock /> : <ClerkFooterAccountBlock likelySignedIn={likelySignedIn} />}
    </div>
  )
}
