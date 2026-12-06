import { useState } from 'react'
import { useTranslation } from 'react-i18next'

import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { setMyFacts, type Case, type PartyRole } from '@/lib/api'
import { factQuestions, type FactKey } from '@/lib/facts'
import { outlineOnCard } from '@/lib/pill'

function current(facts: Record<string, unknown>, group: string, key: string): boolean | null {
  const values = facts[group]
  if (!values || typeof values !== 'object') return null
  const value = (values as Record<string, unknown>)[key]
  return typeof value === 'boolean' ? value : null
}

// The client's yes/no answers on a case; each one saves and the checklist follows.
export default function FactsCard({
  caseFile,
  role,
  onSaved,
}: {
  caseFile: Case
  role: PartyRole
  onSaved: () => Promise<void>
}) {
  const { t } = useTranslation()
  const [busy, setBusy] = useState<FactKey | null>(null)
  const [error, setError] = useState<string | null>(null)
  const questions = factQuestions(role)

  async function save(key: FactKey, value: boolean) {
    setBusy(key)
    setError(null)
    try {
      await setMyFacts(caseFile.id, { [key]: value })
      await onSaved()
    } catch (err) {
      setError(t('portal.facts.error', { detail: err instanceof Error ? err.message : String(err) }))
    } finally {
      setBusy(null)
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg">{t('portal.facts.title')}</CardTitle>
        <CardDescription>{t('portal.facts.description')}</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        {questions.map(({ key, group }) => {
          const value = current(caseFile.facts, group, key)
          return (
            <div key={key} role="group" aria-label={t(`portal.facts.q.${key}`)} className="flex flex-wrap items-center gap-3">
              <p className="min-w-0 flex-1 text-sm">{t(`portal.facts.q.${key}`)}</p>
              {[true, false].map((answer) => (
                <Button
                  key={String(answer)}
                  size="sm"
                  variant={value === answer ? 'default' : 'outline'}
                  className={value === answer ? undefined : outlineOnCard}
                  aria-pressed={value === answer}
                  disabled={busy !== null}
                  onClick={() => void save(key, answer)}
                >
                  {answer ? t('portal.facts.yes') : t('portal.facts.no')}
                </Button>
              ))}
            </div>
          )
        })}
        {error && (
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
        )}
      </CardContent>
    </Card>
  )
}
