import type { Metadata } from 'next'
import { apiGetAnalyticsDeepDive, apiGetStats } from '@/lib/betting-api'
import type { SystemStats } from '@/lib/types'
import { AnalyticsClient } from './analytics-client'
import { Suspense } from 'react'

export const revalidate = 1800 // OPS-66: lengthened from 300s; the data behind this page changes on a 30-minute-or-slower cadence, and every regeneration is a billed ISR write + origin render

export const metadata: Metadata = {
  title: 'Analytics',
  description:
    'Bankroll simulation, edge-bucket calibration, per-book results and system health for every tracked Beezy strategy.',
}

export default async function AnalyticsPage() {
  const [data, stats] = await Promise.all([
    apiGetAnalyticsDeepDive('EV').catch(() => null),
    apiGetStats().then(s => s.bySystem).catch(() => [] as SystemStats[]),
  ])
  return <Suspense><AnalyticsClient initial={data} stats={stats} /></Suspense>
}
