import { useCallback, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { Check, Download, FilePlus2, Undo2 } from 'lucide-react'

import LoadError from '@/components/case/LoadError'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Label } from '@/components/ui/label'
import { Skeleton } from '@/components/ui/skeleton'
import { Textarea } from '@/components/ui/textarea'
import {
  approveDraft,
  DraftBlockedError,
  draftFileUrl,
  generateDraft,
  getCurrentDraft,
  sendBackDraft,
  type Draft,
  type DraftBlocked,
} from '@/lib/api'
import { formatRelative } from '@/lib/format'
import { outlineOnCard } from '@/lib/pill'
import { usePolling } from '@/lib/usePolling'

const STATUS_VARIANT = { generated: 'outline', approved: 'default', sent_back: 'outline', out_of_date: 'destructive' } as const

// The contract draft (docs/product.md 3, step 7): generated only from confirmed values; the notary approves it
// or sends it back with a comment, and downloads the Word file for final edits.
export default function DraftTab({ caseId }: { caseId: number }) {
  const { t } = useTranslation()
  // Wrapped, so "no draft yet" (current: null) differs from "not loaded yet" (data: null).
  const draft = usePolling(
    useCallback(() => getCurrentDraft(caseId).then((current) => ({ current })), [caseId]),
    15_000,
  )
  const [busy, setBusy] = useState(false)
  const [blocked, setBlocked] = useState<DraftBlocked | null>(null)
  const [error, setError] = useState<string | null>(null)

  async function generate() {
    setBusy(true)
    setBlocked(null)
    setError(null)
    try {
      await generateDraft(caseId)
      await draft.reload()
    } catch (err) {
      if (err instanceof DraftBlockedError) setBlocked(err.blocked)
      else setError(t('workspace.draft.generateError', { detail: err instanceof Error ? err.message : String(err) }))
    } finally {
      setBusy(false)
    }
  }

  if (draft.data === null && !draft.loading) {
    return <LoadError title={t('workspace.draft.loadError')} error={draft.error ?? ''} onRetry={() => void draft.reload()} />
  }

  const current = draft.data?.current ?? null
  return (
    <div className="flex max-w-3xl flex-col gap-6">
      <Card>
        <CardHeader>
          <CardTitle className="text-lg">{t('workspace.draft.title')}</CardTitle>
          <CardDescription>{t('workspace.draft.description')}</CardDescription>
          {draft.error && draft.data && (
            <p role="alert" className="text-xs text-destructive">
              {t('dashboard.refreshError', { detail: draft.error })}
            </p>
          )}
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          {draft.loading ? (
            <Skeleton className="h-16" aria-label={t('dashboard.loading')} />
          ) : current ? (
            <CurrentDraft key={current.id} draft={current} onChanged={draft.reload} />
          ) : (
            <p className="text-muted-foreground">{t('workspace.draft.none')}</p>
          )}

          {!draft.loading && current?.status !== 'approved' && (
            <div className="flex flex-wrap items-center gap-3">
              <Button
                variant={current ? 'outline' : 'default'}
                className={current ? outlineOnCard : undefined}
                disabled={busy}
                onClick={() => void generate()}
              >
                <FilePlus2 aria-hidden />
                {current ? t('workspace.draft.regenerate') : t('workspace.draft.generate')}
              </Button>
              {error && (
                <p role="alert" className="text-sm text-destructive">
                  {error}
                </p>
              )}
            </div>
          )}
          {blocked && <Blocked blocked={blocked} caseId={caseId} />}
        </CardContent>
      </Card>
    </div>
  )
}

function CurrentDraft({ draft, onChanged }: { draft: Draft; onChanged: () => Promise<void> }) {
  const { t, i18n } = useTranslation()
  const [comment, setComment] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function decide(decision: 'approve' | 'sendBack') {
    if (decision === 'sendBack' && !comment.trim()) {
      setError(t('workspace.draft.commentRequired'))
      return
    }
    setBusy(true)
    setError(null)
    try {
      if (decision === 'approve') await approveDraft(draft.id)
      else await sendBackDraft(draft.id, comment.trim())
      setComment('')
      await onChanged()
    } catch (err) {
      setError(t('workspace.draft.decideError', { detail: err instanceof Error ? err.message : String(err) }))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="flex flex-col gap-3">
      <p className="flex flex-wrap items-center gap-2">
        <span className="font-medium">{t('workspace.draft.version', { version: draft.version })}</span>
        <Badge
          variant={STATUS_VARIANT[draft.status]}
          className={STATUS_VARIANT[draft.status] === 'outline' ? 'text-card-foreground' : undefined}
        >
          {t(`workspace.draft.status.${draft.status}`)}
        </Badge>
        <span className="text-xs text-muted-foreground">
          <time dateTime={draft.created_at}>{formatRelative(draft.created_at, new Date(), i18n.language)}</time>
        </span>
      </p>
      {draft.status === 'sent_back' && draft.comment && (
        <p className="rounded-lg bg-muted/60 p-2 text-sm">{t('workspace.draft.sentBackWith', { comment: draft.comment })}</p>
      )}
      {draft.status === 'out_of_date' && <p className="text-sm text-destructive">{t('workspace.draft.outOfDate')}</p>}
      <div>
        <Button variant="outline" className={outlineOnCard} asChild>
          <a href={draftFileUrl(draft.id)}>
            <Download aria-hidden />
            {t('workspace.draft.download')}
          </a>
        </Button>
      </div>
      {draft.status === 'generated' && (
        <div className="flex flex-col gap-2 border-t border-border pt-3">
          <Label htmlFor="draft-comment">{t('workspace.draft.comment')}</Label>
          <Textarea id="draft-comment" rows={2} value={comment} onChange={(event) => setComment(event.target.value)} />
          <div className="flex flex-wrap items-center gap-3">
            <Button disabled={busy} onClick={() => void decide('approve')}>
              <Check aria-hidden />
              {t('workspace.draft.approve')}
            </Button>
            <Button variant="outline" className={outlineOnCard} disabled={busy} onClick={() => void decide('sendBack')}>
              <Undo2 aria-hidden />
              {t('workspace.draft.sendBack')}
            </Button>
            {error && (
              <p role="alert" className="text-sm text-destructive">
                {error}
              </p>
            )}
          </div>
        </div>
      )}
    </div>
  )
}

// A 409 from generating: the draft is built from confirmed values only, so it says what is still missing.
function Blocked({ blocked, caseId }: { blocked: DraftBlocked; caseId: number }) {
  const { t } = useTranslation()
  return (
    <div role="alert" className="rounded-lg bg-destructive/5 p-3 text-sm">
      <p className="font-medium text-destructive">{t('workspace.draft.blocked')}</p>
      <ul className="mt-1 list-disc pl-5">
        {blocked.unconfirmed_fields.length > 0 && (
          <li>
            {t('workspace.draft.unconfirmed', {
              list: blocked.unconfirmed_fields.map((key) => t(`fieldKeys.${key}`, { defaultValue: key })).join(', '),
            })}{' '}
            <Link to={`/cases/${caseId}/form`} className="underline underline-offset-2">
              {t('workspace.tabs.form')}
            </Link>
          </li>
        )}
        {blocked.missing_placeholders.length > 0 && (
          <li>{t('workspace.draft.placeholders', { list: blocked.missing_placeholders.join(', ') })}</li>
        )}
        {blocked.open_legal_questions.length > 0 && (
          <li>
            {t('workspace.draft.questions', { count: blocked.open_legal_questions.length })}{' '}
            <Link to={`/cases/${caseId}/findings`} className="underline underline-offset-2">
              {t('workspace.tabs.findings')}
            </Link>
          </li>
        )}
      </ul>
    </div>
  )
}
