import { Loader2 } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Navigate, Outlet } from 'react-router'

import type { Role } from '@/lib/api'
import { homeFor, useSession } from '@/lib/session'

// Signed-in pages only: waits for GET /api/me, sends signed-out users to /login, shows a failed /me as it is.
export function RequireAuth() {
  const { t } = useTranslation()
  const session = useSession()

  if (session.status === 'loading') {
    return (
      <div role="status" className="flex min-h-svh items-center justify-center gap-2 text-muted-foreground">
        <Loader2 className="size-5 animate-spin" aria-hidden />
        {t('session.loading')}
      </div>
    )
  }
  if (session.status === 'error') {
    return (
      <div className="flex min-h-svh items-center justify-center p-6">
        <p role="alert" className="max-w-md text-center text-destructive">
          {t('session.error', { detail: session.message })}
        </p>
      </div>
    )
  }
  if (session.status === 'signedOut') return <Navigate to="/login" replace />
  return <Outlet />
}

// Pages for some roles only: anyone else goes to their own home.
export function RequireRole({ roles }: { roles: Role[] }) {
  const session = useSession()
  if (session.status !== 'signedIn') return null
  if (!roles.includes(session.user.role)) return <Navigate to={homeFor(session.user.role)} replace />
  return <Outlet />
}

export function HomeRedirect() {
  const session = useSession()
  if (session.status !== 'signedIn') return null
  return <Navigate to={homeFor(session.user.role)} replace />
}
