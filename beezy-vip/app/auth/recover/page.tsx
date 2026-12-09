import { redirect } from 'next/navigation'
import { AUTH_DISABLED } from '@/lib/auth-mode'
import { HandoffShell } from '@/components/auth/handoff-shell'

export const dynamic = 'force-dynamic'

export default function AuthRecoverPage() {
  if (AUTH_DISABLED) {
    redirect('/')
  }

  return (
    <main className="mx-auto flex min-h-[60vh] max-w-page items-center justify-center px-6 py-12">
      <HandoffShell />
    </main>
  )
}
