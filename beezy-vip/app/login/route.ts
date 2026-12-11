import type { NextRequest } from 'next/server'
import { entryResponse } from '@/lib/auth/entry'

export const dynamic = 'force-dynamic'

export async function GET(req: NextRequest) {
  return entryResponse(req, { mode: 'signin', siteDefaultReturnTo: '/dashboard' })
}
