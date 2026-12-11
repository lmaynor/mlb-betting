import type { Metadata } from 'next'
import { cookies } from 'next/headers'
import { PricingSection } from '@/components/landing/pricing'
import { jsonLdString, pricingLd } from '@/lib/seo'
import { AUTH_DISABLED } from '@/lib/auth-mode'

export const metadata: Metadata = {
  title: 'Pricing: $19/mo single-sport, $39/mo all-access',
  description:
    'beezy.fyi pricing: Single-Sport Pass $19/mo, All-Access Pro $39/mo, All-Access Pro Annual $299/yr.',
}

export default async function PricingPage() {
  const clientUat = AUTH_DISABLED ? undefined : (await cookies()).get('__client_uat')?.value
  const likelySignedIn = Boolean(clientUat && clientUat !== '0')

  return (
    <>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: jsonLdString(pricingLd()) }} />
      <PricingSection authDisabled={AUTH_DISABLED} likelySignedIn={likelySignedIn} />
    </>
  )
}
