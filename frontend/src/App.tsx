import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Navigate, Route, Routes } from 'react-router'

import AppShell from '@/components/AppShell'
import { HomeRedirect, RequireAuth, RequireRole } from '@/components/RequireAuth'
import CasesPage from '@/pages/CasesPage'
import CaseWorkspacePage from '@/pages/CaseWorkspacePage'
import BookingPage from '@/pages/BookingPage'
import CapabilitiesPage from '@/pages/CapabilitiesPage'
import DashboardPage from '@/pages/DashboardPage'
import PortalCasePage from '@/pages/PortalCasePage'
import PortalPage from '@/pages/PortalPage'
import LoginPage from '@/pages/LoginPage'

// Backend status page from the scaffold, now at /health: it proves the proxy, the backend and the database work.

type HealthState = { kind: 'checking' } | { kind: 'ok' } | { kind: 'error'; detail: string }

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/health" element={<HealthPage />} />
      <Route element={<RequireAuth />}>
        <Route index element={<HomeRedirect />} />
        <Route element={<AppShell />}>
          <Route element={<RequireRole roles={['notary']} />}>
            <Route path="/dashboard" element={<DashboardPage />} />
            <Route path="/cases" element={<CasesPage />} />
            <Route path="/cases/:caseId/:tab?" element={<CaseWorkspacePage />} />
            <Route path="/capabilities" element={<CapabilitiesPage />} />
          </Route>
          <Route element={<RequireRole roles={['seller', 'buyer']} />}>
            <Route path="/portal" element={<PortalPage />} />
            <Route path="/portal/book" element={<BookingPage />} />
            <Route path="/portal/cases/:caseId" element={<PortalCasePage />} />
          </Route>
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

function HealthPage() {
  const { t } = useTranslation()
  const [health, setHealth] = useState<HealthState>({ kind: 'checking' })

  useEffect(() => {
    const controller = new AbortController()
    fetch('/api/health', { signal: controller.signal })
      .then(async (response) => {
        const body: unknown = await response.json().catch(() => null)
        if (response.ok) {
          setHealth({ kind: 'ok' })
          return
        }
        const database =
          body && typeof body === 'object' && 'database' in body ? String(body.database) : null
        setHealth({ kind: 'error', detail: database ?? `HTTP ${response.status}` })
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return
        setHealth({ kind: 'error', detail: error instanceof Error ? error.message : String(error) })
      })
    return () => controller.abort()
  }, [])

  return (
    <main className="mx-auto flex min-h-svh max-w-2xl flex-col justify-center gap-3 p-8">
      <h1 className="font-heading text-3xl font-semibold">{t('app.name')}</h1>
      <p className="text-muted-foreground">{t('app.tagline')}</p>
      <p role="status" className={health.kind === 'error' ? 'text-destructive' : undefined}>
        {health.kind === 'error' ? t('health.error', { detail: health.detail }) : t(`health.${health.kind}`)}
      </p>
    </main>
  )
}
