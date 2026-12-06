import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { ChevronRight } from 'lucide-react'

import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import type { CaseSummary } from '@/lib/api'
import { formatAppointment } from '@/lib/format'

const STATUS_VARIANT = { open: 'secondary', approved: 'default', cancelled: 'outline' } as const

// Upcoming appointments with the backend's one-line reason (Ready · Blocked: … · Waiting on seller …).
export default function UpcomingCard({ cases }: { cases: CaseSummary[] }) {
  const { t, i18n } = useTranslation()
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg">{t('dashboard.upcoming.title')}</CardTitle>
      </CardHeader>
      <CardContent>
        {cases.length === 0 ? (
          <p className="py-6 text-center text-muted-foreground">{t('dashboard.upcoming.empty')}</p>
        ) : (
          <ul className="divide-y divide-border">
            {cases.map((item) => (
              <li key={item.id}>
                <Link
                  to={`/cases/${item.id}`}
                  className="-mx-2 flex items-center gap-3 rounded-lg px-2 py-3 outline-none hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50"
                >
                  <div className="w-28 shrink-0 text-xs text-muted-foreground">
                    {item.appointment_at ? (
                      <time dateTime={item.appointment_at}>
                        {formatAppointment(item.appointment_at, i18n.language)}
                      </time>
                    ) : (
                      t('dashboard.upcoming.noTime')
                    )}
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-medium">{item.number}</span>
                      <Badge
                        variant={STATUS_VARIANT[item.status]}
                        className={item.status === 'cancelled' ? 'text-card-foreground' : undefined}
                      >{t(`dashboard.upcoming.status.${item.status}`)}</Badge>
                    </p>
                    <p className="truncate text-sm">
                      {item.parties.map((party) => party.display_name).join(' · ') || t('dashboard.upcoming.noParties')}
                    </p>
                    <p className="text-xs text-muted-foreground">{item.reason}</p>
                  </div>
                  <ChevronRight className="size-4 shrink-0 text-muted-foreground" aria-hidden />
                </Link>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  )
}
