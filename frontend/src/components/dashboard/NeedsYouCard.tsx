import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { CalendarPlus, ChevronRight, FileSignature, ListChecks, Scale, type LucideIcon } from 'lucide-react'

import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { acceptBooking, declineBooking, type NeedsYou } from '@/lib/api'
import { formatAppointment } from '@/lib/format'

const ICONS: Record<NeedsYou['kind'], LucideIcon> = {
  booking: CalendarPlus,
  fields_to_confirm: ListChecks,
  legal_question: Scale,
  draft_to_approve: FileSignature,
}

// What waits on the notary, sorted by appointment (the backend's order). Booking requests are decided here;
// everything else opens its case.
export default function NeedsYouCard({ items, onChanged }: { items: NeedsYou[]; onChanged: () => Promise<void> }) {
  const { t } = useTranslation()
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg">{t('dashboard.needsYou.title')}</CardTitle>
        <CardDescription>{t('dashboard.needsYou.description')}</CardDescription>
      </CardHeader>
      <CardContent>
        {items.length === 0 ? (
          <p className="py-6 text-center text-muted-foreground">{t('dashboard.needsYou.empty')}</p>
        ) : (
          <ul className="divide-y divide-border">
            {items.map((item) => (
              <NeedsYouRow key={`${item.kind}-${item.ref_id}`} item={item} onChanged={onChanged} />
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  )
}

function NeedsYouRow({ item, onChanged }: { item: NeedsYou; onChanged: () => Promise<void> }) {
  const { t, i18n } = useTranslation()
  const [busy, setBusy] = useState<'accept' | 'decline' | null>(null)
  const [error, setError] = useState<string | null>(null)
  const Icon = ICONS[item.kind]

  async function decide(decision: 'accept' | 'decline') {
    setBusy(decision)
    setError(null)
    try {
      await (decision === 'accept' ? acceptBooking : declineBooking)(item.ref_id)
      await onChanged()
    } catch (err) {
      setError(t('dashboard.needsYou.decideError', { detail: err instanceof Error ? err.message : String(err) }))
    } finally {
      setBusy(null)
    }
  }

  return (
    <li className="flex flex-col gap-2 py-3 sm:flex-row sm:items-center sm:gap-3">
      <div className="flex min-w-0 flex-1 items-start gap-3">
        <span className="mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-lg bg-accent text-accent-foreground">
          <Icon className="size-4" aria-hidden />
        </span>
        <div className="min-w-0">
          <p className="font-medium">{item.title}</p>
          <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted-foreground">
            <span>{t(`dashboard.needsYou.kind.${item.kind}`)}</span>
            {item.appointment_at && (
              <>
                <span aria-hidden>·</span>
                <time dateTime={item.appointment_at}>{formatAppointment(item.appointment_at, i18n.language)}</time>
              </>
            )}
            {item.outside_hours && <Badge variant="outline" className="text-card-foreground">{t('dashboard.needsYou.outsideHours')}</Badge>}
          </p>
          {error && (
            <p role="alert" className="mt-1 text-xs text-destructive">
              {error}
            </p>
          )}
        </div>
      </div>
      <div className="flex shrink-0 gap-2 pl-11 sm:pl-0">
        {item.kind === 'booking' ? (
          <>
            <Button size="sm" disabled={busy !== null} onClick={() => void decide('accept')}>
              {t('dashboard.needsYou.accept')}
            </Button>
            <Button size="sm" variant="outline" className="bg-card text-card-foreground hover:bg-muted hover:text-card-foreground" disabled={busy !== null} onClick={() => void decide('decline')}>
              {t('dashboard.needsYou.decline')}
            </Button>
          </>
        ) : (
          item.case_id !== null && (
            <Button size="sm" variant="outline" className="bg-card text-card-foreground hover:bg-muted hover:text-card-foreground" asChild>
              <Link to={`/cases/${item.case_id}`}>
                {t('dashboard.needsYou.open')}
                <ChevronRight aria-hidden />
              </Link>
            </Button>
          )
        )}
      </div>
    </li>
  )
}
