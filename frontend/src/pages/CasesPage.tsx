import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { ChevronRight } from 'lucide-react'

import CaseStatusBadge from '@/components/case/CaseStatusBadge'
import LoadError from '@/components/case/LoadError'
import { Card, CardContent } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { getCases } from '@/lib/api'
import { formatAppointment } from '@/lib/format'
import { usePolling } from '@/lib/usePolling'

// Every case of the signed-in notary, from GET /api/cases.
export default function CasesPage() {
  const { t, i18n } = useTranslation()
  const cases = usePolling(getCases, 30_000)

  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-6">
      <h1 className="text-2xl font-semibold">{t('pages.cases.title')}</h1>
      {cases.data ? (
        <Card>
          <CardContent>
            {cases.data.length === 0 ? (
              <p className="py-6 text-center text-muted-foreground">{t('cases.empty')}</p>
            ) : (
              <ul className="divide-y divide-border">
                {cases.data.map((item) => (
                  <li key={item.id}>
                    <Link
                      to={`/cases/${item.id}`}
                      className="-mx-2 flex items-center gap-3 rounded-lg px-2 py-3 outline-none hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50"
                    >
                      <div className="min-w-0 flex-1">
                        <p className="flex flex-wrap items-center gap-2">
                          <span className="font-mono text-xs font-medium">{item.number}</span>
                          <CaseStatusBadge status={item.status} />
                        </p>
                        <p className="truncate text-sm">
                          {item.parties.map((party) => party.display_name).join(' · ') ||
                            t('dashboard.upcoming.noParties')}
                        </p>
                        <p className="text-xs text-muted-foreground">{item.reason}</p>
                      </div>
                      <p className="hidden w-36 shrink-0 text-right text-xs text-muted-foreground sm:block">
                        {item.appointment_at
                          ? formatAppointment(item.appointment_at, i18n.language)
                          : t('dashboard.upcoming.noTime')}
                      </p>
                      <ChevronRight className="size-4 shrink-0 text-muted-foreground" aria-hidden />
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      ) : cases.loading ? (
        <Card aria-label={t('dashboard.loading')}>
          <CardContent className="flex flex-col gap-3">
            {[0, 1, 2].map((row) => (
              <Skeleton key={row} className="h-12" />
            ))}
          </CardContent>
        </Card>
      ) : (
        <LoadError title={t('cases.loadError')} error={cases.error ?? ''} onRetry={() => void cases.reload()} />
      )}
    </div>
  )
}
