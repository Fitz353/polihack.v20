import { useCallback, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router'
import { ArrowLeft, ChevronLeft, ChevronRight, Send } from 'lucide-react'

import LoadError from '@/components/case/LoadError'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { ApiError, createBooking, getSlots, type PropertyType, type Slot } from '@/lib/api'
import { factQuestions, type FactKey } from '@/lib/facts'
import { addDays, bookingWeek, formatAppointment, formatDay, formatTime, officeDate } from '@/lib/format'
import { outlineOnCard } from '@/lib/pill'
import { useSession } from '@/lib/session'
import { usePolling } from '@/lib/usePolling'

const PROPERTY_TYPES: PropertyType[] = ['apartment', 'house']
const WORKDAYS = 5

// A seller or buyer asks for a free hour (docs/product.md 4.3): a week at a time, Monday to Friday, then what
// they sell or buy and the yes/no answers that shape the checklist. The notary accepts or declines the request.
export default function BookingPage() {
  const { t, i18n } = useTranslation()
  const session = useSession()
  const navigate = useNavigate()
  const thisWeek = bookingWeek(officeDate(new Date()))
  const [week, setWeek] = useState(thisWeek)
  // Bumped after a 409, so the free hours load again.
  const [slotsVersion, setSlotsVersion] = useState(0)
  const [picked, setPicked] = useState<Slot | null>(null)
  const [propertyType, setPropertyType] = useState<PropertyType>('apartment')
  const [answers, setAnswers] = useState<Partial<Record<FactKey, boolean>>>({})
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  if (session.status !== 'signedIn' || session.user.role === 'notary') return null
  const role = session.user.role
  const days = weekDays(week)

  function moveWeek(by: number) {
    setWeek(addDays(week, by * 7))
    setPicked(null)
  }

  async function request() {
    if (!picked) return
    setBusy(true)
    setError(null)
    try {
      await createBooking({ party_role: role, property_type: propertyType, slot_start: picked.start, answers })
      navigate('/portal')
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        setPicked(null)
        setError(t('booking.taken'))
        setSlotsVersion((version) => version + 1)
      } else {
        setError(t('booking.error', { detail: err instanceof Error ? err.message : String(err) }))
      }
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="mx-auto flex max-w-4xl flex-col gap-6">
      <Link to="/portal" className="flex w-fit items-center gap-1.5 text-sm text-foreground/70 hover:text-foreground">
        <ArrowLeft className="size-4" aria-hidden />
        {t('pages.portal.title')}
      </Link>
      <h1 className="text-2xl font-semibold">{t('booking.title')}</h1>

      <Card>
        <CardHeader>
          <CardTitle className="text-lg">{t('booking.slots.title')}</CardTitle>
          <CardDescription>{t('booking.slots.description')}</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          <div className="flex items-center justify-between gap-2">
            <Button
              size="sm"
              variant="outline"
              className={outlineOnCard}
              disabled={week <= thisWeek}
              onClick={() => moveWeek(-1)}
            >
              <ChevronLeft aria-hidden />
              {t('booking.slots.previous')}
            </Button>
            <p className="text-sm font-medium" aria-live="polite">
              {t('booking.slots.week', { from: formatDay(days[0], i18n.language), to: formatDay(days[WORKDAYS - 1], i18n.language) })}
            </p>
            <Button size="sm" variant="outline" className={outlineOnCard} onClick={() => moveWeek(1)}>
              {t('booking.slots.next')}
              <ChevronRight aria-hidden />
            </Button>
          </div>
          {/* Keyed by week: a new week starts empty, never showing the previous week's hours or hiding its error. */}
          <WeekSlots key={week} week={week} version={slotsVersion} picked={picked} onPick={setPicked} />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-lg">{t('booking.about.title')}</CardTitle>
          <CardDescription>{t('booking.about.description')}</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-3">
          <div role="group" aria-label={t('booking.about.property')} className="flex flex-wrap items-center gap-3">
            <p className="min-w-0 flex-1 text-sm">{t('booking.about.property')}</p>
            {PROPERTY_TYPES.map((type) => (
              <Button
                key={type}
                size="sm"
                variant={propertyType === type ? 'default' : 'outline'}
                className={propertyType === type ? undefined : outlineOnCard}
                aria-pressed={propertyType === type}
                onClick={() => setPropertyType(type)}
              >
                {t(`portal.bookings.property.${type}`)}
              </Button>
            ))}
          </div>
          {factQuestions(role).map(({ key }) => (
            <div key={key} role="group" aria-label={t(`portal.facts.q.${key}`)} className="flex flex-wrap items-center gap-3">
              <p className="min-w-0 flex-1 text-sm">{t(`portal.facts.q.${key}`)}</p>
              {[true, false].map((answer) => (
                <Button
                  key={String(answer)}
                  size="sm"
                  variant={answers[key] === answer ? 'default' : 'outline'}
                  className={answers[key] === answer ? undefined : outlineOnCard}
                  aria-pressed={answers[key] === answer}
                  onClick={() => setAnswers({ ...answers, [key]: answer })}
                >
                  {answer ? t('portal.facts.yes') : t('portal.facts.no')}
                </Button>
              ))}
            </div>
          ))}
        </CardContent>
      </Card>

      <div className="flex flex-col items-end gap-2">
        <p className="text-sm text-foreground/70" aria-live="polite">
          {picked ? t('booking.picked', { when: formatAppointment(picked.start, i18n.language) }) : t('booking.pickFirst')}
        </p>
        <Button disabled={!picked || busy} onClick={() => void request()}>
          <Send aria-hidden />
          {busy ? t('booking.sending') : t('booking.request')}
        </Button>
        {error && (
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
        )}
      </div>
    </div>
  )
}

function weekDays(week: string): string[] {
  return Array.from({ length: WORKDAYS }, (_, index) => addDays(week, index))
}

// The free hours of one week, each under its office day.
function WeekSlots({
  week,
  version,
  picked,
  onPick,
}: {
  week: string
  version: number
  picked: Slot | null
  onPick: (slot: Slot) => void
}) {
  const { t, i18n } = useTranslation()
  const slots = usePolling(
    // eslint-disable-next-line react-hooks/exhaustive-deps -- `version` only asks for a fresh load
    useCallback(() => getSlots(week, addDays(week, WORKDAYS - 1)), [week, version]),
    60_000,
  )
  const days = weekDays(week)
  const byDay = new Map<string, Slot[]>(days.map((day) => [day, []]))
  for (const slot of slots.data ?? []) byDay.get(officeDate(slot.start))?.push(slot)

  if (!slots.data) {
    return slots.error ? (
      <LoadError title={t('booking.slots.loadError')} error={slots.error} onRetry={() => void slots.reload()} />
    ) : (
      <Skeleton className="h-40" aria-label={t('dashboard.loading')} />
    )
  }
  return (
    <>
      {slots.data.length === 0 ? (
        <p className="py-6 text-center text-muted-foreground">{t('booking.slots.none')}</p>
      ) : (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
          {days.map((day) => (
            <div key={day} role="group" aria-label={formatDay(day, i18n.language)} className="flex flex-col gap-1.5">
              <p className="text-xs font-medium text-muted-foreground">{formatDay(day, i18n.language)}</p>
              {byDay.get(day)?.length ? (
                byDay.get(day)?.map((slot) => {
                  const selected = picked?.start === slot.start
                  return (
                    <Button
                      key={slot.start}
                      size="sm"
                      variant={selected ? 'default' : 'outline'}
                      className={selected ? undefined : outlineOnCard}
                      aria-pressed={selected}
                      onClick={() => onPick(slot)}
                    >
                      {formatTime(slot.start, i18n.language)}
                    </Button>
                  )
                })
              ) : (
                <p className="text-xs text-muted-foreground">{t('booking.slots.dayFull')}</p>
              )}
            </div>
          ))}
        </div>
      )}
      {slots.error && (
        <p role="alert" className="text-xs text-destructive">
          {t('dashboard.refreshError', { detail: slots.error })}
        </p>
      )}
    </>
  )
}
