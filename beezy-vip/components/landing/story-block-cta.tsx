'use client'

import Link from 'next/link'
import { SignedIn, SignedOut } from '@clerk/nextjs'

function SignedOutStoryBlockAccountCta() {
  return (
    <Link href="/signup" className="text-signal hover:underline">
      {'Create an Account \u2192'}
    </Link>
  )
}

function ClerkStoryBlockAccountCta() {
  return (
    <>
      <SignedOut>
        <SignedOutStoryBlockAccountCta />
      </SignedOut>
      <SignedIn>
        <Link href="/picks" className="text-signal hover:underline">
          {"Today's picks \u2192"}
        </Link>
      </SignedIn>
    </>
  )
}

/** `authDisabled` (lib/auth-mode.ts) renders the signed-out link with no Clerk components, so it works without a ClerkProvider. */
export function StoryBlockAccountCta({ authDisabled = false }: { authDisabled?: boolean }) {
  return authDisabled ? <SignedOutStoryBlockAccountCta /> : <ClerkStoryBlockAccountCta />
}
