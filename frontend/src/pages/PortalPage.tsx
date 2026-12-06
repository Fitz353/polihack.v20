import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { CalendarPlus, ChevronRight } from 'lucide-react'

import CaseStatusBadge from '@/components/case/CaseStatusBadge'
import LoadError from '@/components/case/LoadError'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { getBookings, getCases, type Booking } from '@/lib/api'
import { formatAppointment } from '@/lib/format'
import { usePolling } from '@/lib/usePolling'
import { useSession } from '@/lib/session'

const BOOKING_VARIANT = { pending: 'outline', accepted: 'secondary', declined: 'destructive' } as const

// The seller's or buyer's home (docs/product.md 4.3): their cases and their booking requests.
export default function PortalPage() {
  const { t, i18n } = useTranslation()
  const session = useSession()
  const cases = usePolling(getCases, 30_000)
  const bookings = usePolling(getBookings, 30_000)
  const name = session.status === 'signedIn' ? session.user.display_name : ''

  return (
    <div className="mx-auto flex max-w-4xl flex-col gap-6">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-sm text-foreground/70">{t('portal.hello', { name })}</p>
          <h1 className="text-2xl font-semibold">{t('pages.portal.title')}</h1>
        </div>
        <Button asChild>
          <Link to="/portal/book">
            <CalendarPlus aria-hidden />
            {t('portal.book')}
          </Link>
        </Button>
      </header>

      {cases.data ? (
        <Card>
          <CardHeader>
            <CardTitle className="text-lg">{t('portal.cases.title')}</CardTitle>
          </CardHeader>
          <CardContent>
            {cases.data.length === 0 ? (
              <p className="py-6 text-center text-muted-foreground">{t('portal.cases.empty')}</p>
            ) : (
              <ul className="divide-y divide-border">
                {cases.data.map((item) => (
                  <li key={item.id}>
                    <Link
                      to={`/portal/cases/${item.id}`}
                      className="-mx-2 flex items-center gap-3 rounded-lg px-2 py-3 outline-none hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50"
                    >
                      <div className="min-w-0 flex-1">
                        <p className="flex flex-wrap items-center gap-2">
                          <span className="font-mono text-xs font-medium">{item.number}</span>
                          <CaseStatusBadge status={item.status} />
                        </p>
                        <p className="text-sm">
                          {item.appointment_at
                            ? t('workspace.appointment', { when: formatAppointment(item.appointment_at, i18n.language) })
                            : t('dashboard.upcoming.noTime')}
                        </p>
                      </div>
                      <ChevronRight className="size-4 shrink-0 text-muted-foreground" aria-hidden />
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      ) : cases.loading ? (
        <Skeleton className="h-24 bg-sidebar-accent" aria-label={t('dashboard.loading')} />
      ) : (
        <LoadError title={t('cases.loadError')} error={cases.error ?? ''} onRetry={() => void cases.reload()} />
      )}

      <Card>
        <CardHeader>
          <CardTitle className="text-lg">{t('portal.bookings.title')}</CardTitle>
          <CardDescription>{t('portal.bookings.description')}</CardDescription>
          {bookings.error && (
            <p role="alert" className="text-xs text-destructive">
              {t('dashboard.refreshError', { detail: bookings.error })}
            </p>
          )}
        </CardHeader>
        <CardContent>
          {!bookings.data ? (
            bookings.loading && <Skeleton className="h-12" aria-label={t('dashboard.loading')} />
          ) : bookings.data.length === 0 ? (
            <p className="py-4 text-center text-muted-foreground">{t('portal.bookings.empty')}</p>
          ) : (
            <ul className="divide-y divide-border">
              {bookings.data.map((booking) => (
                <BookingRow key={booking.id} booking={booking} />
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
    </div>
  )
}

function BookingRow({ booking }: { booking: Booking }) {
  const { t, i18n } = useTranslation()
  return (
    <li className="flex flex-wrap items-center gap-2 py-3 text-sm">
      <span className="font-medium">{formatAppointment(booking.slot_start, i18n.language)}</span>
      <span className="text-muted-foreground">· {t(`portal.bookings.property.${booking.property_type}`, { defaultValue: booking.property_type })}</span>
      <Badge
        variant={BOOKING_VARIANT[booking.status]}
        className={booking.status === 'pending' ? 'text-card-foreground' : undefined}
      >
        {t(`portal.bookings.status.${booking.status}`)}
      </Badge>
      {booking.case_id !== null && (
        <Link to={`/portal/cases/${booking.case_id}`} className="ml-auto underline underline-offset-2">
          {t('portal.bookings.openCase')}
        </Link>
      )}
    </li>
  )
}
