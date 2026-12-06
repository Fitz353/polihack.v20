import { useEffect, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { RotateCw } from 'lucide-react'

import AgentFeed from '@/components/dashboard/AgentFeed'
import NeedsYouCard from '@/components/dashboard/NeedsYouCard'
import UpcomingCard from '@/components/dashboard/UpcomingCard'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { getAgentActions, getDashboard } from '@/lib/api'
import { formatToday } from '@/lib/format'
import { usePolling } from '@/lib/usePolling'

const DASHBOARD_EVERY_MS = 15_000
const FEED_EVERY_MS = 5_000

// The notary's start page (docs/product.md 4.1): what needs them, upcoming appointments, what the agents did.
export default function DashboardPage() {
  const { t, i18n } = useTranslation()
  const dashboard = usePolling(getDashboard, DASHBOARD_EVERY_MS)
  const feed = usePolling(getAgentActions, FEED_EVERY_MS)
  // A clock for the date line and "2 minutes ago", ticking with the feed.
  const [now, setNow] = useState(() => new Date())
  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), FEED_EVERY_MS)
    return () => clearInterval(timer)
  }, [])
  const caseNumbers = useMemo(
    () => new Map((dashboard.data?.upcoming ?? []).map((item) => [item.id, item.number])),
    [dashboard.data],
  )
  const agents = dashboard.data?.agents

  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-6">
      <header className="flex flex-col gap-1">
        <p className="text-sm text-foreground/70">{formatToday(now, i18n.language)}</p>
        <h1 className="text-2xl font-semibold">{t('pages.dashboard.title')}</h1>
        {agents && (
          <p className="text-sm text-foreground/80">
            {t('dashboard.summary', {
              documents: t('dashboard.documents', { count: agents.documents_read }),
              conflicts: t('dashboard.conflicts', { count: agents.conflicts_found }),
              requests: t('dashboard.requests', { count: agents.requests_sent }),
            })}
          </p>
        )}
      </header>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="flex flex-col gap-6 lg:col-span-2">
          {dashboard.data ? (
            <>
              {dashboard.error && (
                <p role="alert" className="text-sm text-destructive">
                  {t('dashboard.refreshError', { detail: dashboard.error })}
                </p>
              )}
              <NeedsYouCard items={dashboard.data.needs_you} onChanged={dashboard.reload} />
              <UpcomingCard cases={dashboard.data.upcoming} />
            </>
          ) : dashboard.loading ? (
            <Card aria-label={t('dashboard.loading')}>
              <CardContent className="flex flex-col gap-3">
                <Skeleton className="h-6 w-40" />
                {[0, 1, 2].map((row) => (
                  <Skeleton key={row} className="h-12" />
                ))}
              </CardContent>
            </Card>
          ) : (
            <Card>
              <CardHeader>
                <CardTitle>{t('dashboard.loadError')}</CardTitle>
                <CardDescription role="alert" className="text-destructive">
                  {dashboard.error}
                </CardDescription>
              </CardHeader>
              <CardContent>
                <Button variant="outline" className="bg-card text-card-foreground hover:bg-muted hover:text-card-foreground" onClick={() => void dashboard.reload()}>
                  <RotateCw aria-hidden />
                  {t('dashboard.retry')}
                </Button>
              </CardContent>
            </Card>
          )}
        </div>
        <AgentFeed feed={feed} caseNumbers={caseNumbers} now={now} />
      </div>
    </div>
  )
}
