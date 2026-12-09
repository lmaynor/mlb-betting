import { redirect } from 'next/navigation'
import { AUTH_DISABLED } from '@/lib/auth-mode'

export const dynamic = 'force-dynamic'

export default function AuthRecoverPage() {
  if (AUTH_DISABLED) {
    redirect('/')
  }
  redirect('/auth/handoff')
}
