'use client'

import Link from 'next/link'
import { useUser } from '@clerk/nextjs'

function SignedOutStoryBlockAccountCta() {
  return (
    <Link href="/signup" className="text-signal hover:underline">
      {'Create an Account \u2192'}
    </Link>
  )
}

function SignedInStoryBlockAccountCta() {
  return (
    <Link href="/picks" className="text-signal hover:underline">
      {"Today's picks \u2192"}
    </Link>
  )
}

function ClerkStoryBlockAccountCta({ likelySignedIn = false }: { likelySignedIn?: boolean }) {
  const { isLoaded, isSignedIn } = useUser()
  if (!isLoaded && likelySignedIn) {
    return <span className="inline-block h-[20px] w-[104px]" aria-hidden />
  }
  return isSignedIn ? <SignedInStoryBlockAccountCta /> : <SignedOutStoryBlockAccountCta />
}

/** `authDisabled` (lib/auth-mode.ts) renders the signed-out link with no Clerk components, so it works without a ClerkProvider. */
export function StoryBlockAccountCta({ authDisabled = false, likelySignedIn = false }: { authDisabled?: boolean; likelySignedIn?: boolean }) {
  return authDisabled ? <SignedOutStoryBlockAccountCta /> : <ClerkStoryBlockAccountCta likelySignedIn={likelySignedIn} />
}
