import { useCallback, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Play, Scale } from 'lucide-react'

import { checkDetailLines } from '@/components/case/checkDetails'
import LoadError from '@/components/case/LoadError'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Label } from '@/components/ui/label'
import { Skeleton } from '@/components/ui/skeleton'
import { Textarea } from '@/components/ui/textarea'
import {
  decideLegalQuestion,
  getChecks,
  getLegalQuestions,
  runChecks,
  type CheckResult,
  type CheckStatus,
  type LegalQuestion,
} from '@/lib/api'
import { formatRelative } from '@/lib/format'
import { usePolling } from '@/lib/usePolling'
import { cn } from '@/lib/utils'

const EVERY_MS = 10_000
const STATUS_VARIANT: Record<CheckStatus, 'secondary' | 'destructive' | 'outline'> = {
  passed: 'secondary',
  missing: 'outline',
  conflict: 'destructive',
  needs_review: 'outline',
  out_of_date: 'destructive',
}

// What the checks found and the legal questions they opened (docs/product.md 3, steps 4-5). The checks are
// code, not the model; only the notary decides a legal question.
export default function FindingsTab({ caseId }: { caseId: number }) {
  const { t } = useTranslation()
  const checks = usePolling(useCallback(() => getChecks(caseId), [caseId]), EVERY_MS)
  const questions = usePolling(useCallback(() => getLegalQuestions(caseId), [caseId]), EVERY_MS)
  const [running, setRunning] = useState(false)
  const [runError, setRunError] = useState<string | null>(null)

  async function run() {
    setRunning(true)
    setRunError(null)
    try {
      await runChecks(caseId)
      await Promise.all([checks.reload(), questions.reload()])
    } catch (err) {
      setRunError(t('workspace.findings.runError', { detail: err instanceof Error ? err.message : String(err) }))
    } finally {
      setRunning(false)
    }
  }

  return (
    <div className="grid gap-6 lg:grid-cols-5">
      <div className="lg:col-span-3">
        {checks.data || checks.loading ? (
          <Card>
            <CardHeader>
              <CardTitle className="text-lg">{t('workspace.findings.checksTitle')}</CardTitle>
              <CardDescription>{t('workspace.findings.checksDescription')}</CardDescription>
              <CardAction>
                <Button size="sm" disabled={running} onClick={() => void run()}>
                  <Play aria-hidden />
                  {running ? t('workspace.findings.running') : t('workspace.findings.run')}
                </Button>
              </CardAction>
              {(runError ?? checks.error) && (
                <p role="alert" className="text-xs text-destructive">
                  {runError ?? t('dashboard.refreshError', { detail: checks.error })}
                </p>
              )}
            </CardHeader>
            <CardContent>
              {!checks.data ? (
                <Skeleton className="h-24" aria-label={t('dashboard.loading')} />
              ) : checks.data.length === 0 ? (
                <p className="py-6 text-center text-muted-foreground">{t('workspace.findings.noChecks')}</p>
              ) : (
                <ul className="divide-y divide-border">
                  {checks.data.map((check) => (
                    <CheckRow key={check.check_key} check={check} />
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>
        ) : (
          <LoadError title={t('workspace.findings.loadError')} error={checks.error ?? ''} onRetry={() => void checks.reload()} />
        )}
      </div>

      <div className="lg:col-span-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-lg">{t('workspace.findings.questionsTitle')}</CardTitle>
            <CardDescription>{t('workspace.findings.questionsDescription')}</CardDescription>
            {questions.error && (
              <p role="alert" className="text-xs text-destructive">
                {t('dashboard.refreshError', { detail: questions.error })}
              </p>
            )}
          </CardHeader>
          <CardContent>
            {!questions.data ? (
              questions.loading && <Skeleton className="h-16" aria-label={t('dashboard.loading')} />
            ) : questions.data.length === 0 ? (
              <p className="py-6 text-center text-muted-foreground">{t('workspace.findings.noQuestions')}</p>
            ) : (
              <ul className="flex flex-col gap-4">
                {questions.data.map((question) => (
                  <QuestionRow key={question.id} question={question} onDecided={questions.reload} />
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  )
}

function CheckRow({ check }: { check: CheckResult }) {
  const { t, i18n } = useTranslation()
  const lines = checkDetailLines(t, check.details, i18n.language)
  const problem = check.status === 'conflict' || check.status === 'out_of_date'
  return (
    <li className={cn('py-3', problem && '-mx-2 rounded-lg bg-destructive/5 px-2')}>
      <p className="flex flex-wrap items-center gap-2">
        <span className="font-medium">{t(`checkKeys.${check.check_key}`)}</span>
        <Badge
          variant={STATUS_VARIANT[check.status]}
          className={STATUS_VARIANT[check.status] === 'outline' ? 'text-card-foreground' : undefined}
        >
          {t(`workspace.findings.status.${check.status}`)}
        </Badge>
        <span className="text-xs text-muted-foreground">
          <time dateTime={check.updated_at}>{formatRelative(check.updated_at, new Date(), i18n.language)}</time>
        </span>
      </p>
      {lines.map((line) => (
        <p key={line} className="text-sm text-muted-foreground">
          {line}
        </p>
      ))}
    </li>
  )
}

function QuestionRow({ question, onDecided }: { question: LegalQuestion; onDecided: () => Promise<void> }) {
  const { t } = useTranslation()
  const [decision, setDecision] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const fieldId = `decision-${question.id}`

  async function decide() {
    if (!decision.trim()) {
      setError(t('workspace.findings.decisionRequired'))
      return
    }
    setBusy(true)
    setError(null)
    try {
      await decideLegalQuestion(question.id, decision.trim())
      await onDecided()
    } catch (err) {
      setError(t('workspace.findings.decideError', { detail: err instanceof Error ? err.message : String(err) }))
    } finally {
      setBusy(false)
    }
  }

  return (
    <li className="flex flex-col gap-2">
      <p className="flex items-start gap-2">
        <Scale className="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-hidden />
        <span className="font-medium">{question.question}</span>
      </p>
      {question.status === 'decided' ? (
        <p className="pl-6 text-sm">
          <Badge variant="secondary">{t('workspace.findings.decided')}</Badge> {question.decision}
        </p>
      ) : (
        <div className="flex flex-col gap-2 pl-6">
          <Label htmlFor={fieldId}>{t('workspace.findings.decision')}</Label>
          <Textarea id={fieldId} value={decision} onChange={(event) => setDecision(event.target.value)} rows={2} />
          <div className="flex flex-wrap items-center gap-3">
            <Button size="sm" disabled={busy} onClick={() => void decide()}>
              {t('workspace.findings.decide')}
            </Button>
            {error && (
              <p role="alert" className="text-xs text-destructive">
                {error}
              </p>
            )}
          </div>
        </div>
      )}
    </li>
  )
}
