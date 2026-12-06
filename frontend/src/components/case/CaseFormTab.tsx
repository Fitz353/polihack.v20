import { useCallback, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Check, CheckCheck, TriangleAlert } from 'lucide-react'

import { SourceLine } from '@/a2ui/SourceLine'
import LoadError from '@/components/case/LoadError'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { cn } from '@/lib/utils'
import {
  confirmCleanFields,
  confirmField,
  getCaseFields,
  getDocuments,
  type CaseDocument,
  type CaseField,
} from '@/lib/api'
import { usePolling } from '@/lib/usePolling'

const EVERY_MS = 10_000
const STATUS_VARIANT = { unconfirmed: 'outline', confirmed: 'secondary', out_of_date: 'destructive' } as const

// The contract's data as the agent read it, each value with where it came from; only the notary confirms
// (docs/product.md 3, step 6). A late document marks the values it changed out of date.
export default function CaseFormTab({ caseId }: { caseId: number }) {
  const { t } = useTranslation()
  const fields = usePolling(useCallback(() => getCaseFields(caseId), [caseId]), EVERY_MS)
  // Names each source's document ("Land registry extract, page 1: …").
  const documents = usePolling(useCallback(() => getDocuments(caseId), [caseId]), EVERY_MS)
  const [cleanBusy, setCleanBusy] = useState(false)
  const [cleanMessage, setCleanMessage] = useState<{ kind: 'ok' | 'error'; text: string } | null>(null)

  if (!fields.data) {
    return fields.loading ? (
      <Card aria-label={t('dashboard.loading')}>
        <CardContent className="flex flex-col gap-3">
          {[0, 1, 2].map((row) => (
            <Skeleton key={row} className="h-14" />
          ))}
        </CardContent>
      </Card>
    ) : (
      <LoadError title={t('workspace.form.loadError')} error={fields.error ?? ''} onRetry={() => void fields.reload()} />
    )
  }

  const cleanOpen = fields.data.filter((field) => field.clean && field.status === 'unconfirmed').length
  const documentsById = new Map((documents.data ?? []).map((document) => [document.id, document]))
  // "N confirmed" is old news once new clean values arrive: show the prompt for those instead.
  const shownMessage = cleanMessage?.kind === 'ok' && cleanOpen > 0 ? null : cleanMessage

  async function confirmClean() {
    setCleanBusy(true)
    setCleanMessage(null)
    try {
      const count = await confirmCleanFields(caseId)
      setCleanMessage({ kind: 'ok', text: t('workspace.form.cleanDone', { count }) })
      await fields.reload()
    } catch (err) {
      const detail = err instanceof Error ? err.message : String(err)
      setCleanMessage({ kind: 'error', text: t('workspace.form.confirmError', { detail }) })
    } finally {
      setCleanBusy(false)
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg">{t('workspace.form.title')}</CardTitle>
        <CardDescription>{t('workspace.form.description')}</CardDescription>
        {fields.error && (
          <p role="alert" className="text-xs text-destructive">
            {t('dashboard.refreshError', { detail: fields.error })}
          </p>
        )}
        {documents.error && (
          <p role="alert" className="text-xs text-destructive">
            {t('workspace.form.documentsError', { detail: documents.error })}
          </p>
        )}
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        {(cleanOpen > 0 || shownMessage) && (
          <div className="flex flex-wrap items-center gap-3 rounded-lg bg-accent p-3 text-accent-foreground">
            <CheckCheck className="size-4" aria-hidden />
            <p className="flex-1 text-sm">
              {shownMessage ? (
                <span role={shownMessage.kind === 'error' ? 'alert' : 'status'} className={shownMessage.kind === 'error' ? 'text-destructive' : undefined}>
                  {shownMessage.text}
                </span>
              ) : (
                t('a2ui.confirmClean.text', { count: cleanOpen })
              )}
            </p>
            {cleanOpen > 0 && (
              <Button size="sm" disabled={cleanBusy} onClick={() => void confirmClean()}>
                {t('a2ui.confirmClean.action')}
              </Button>
            )}
          </div>
        )}

        {fields.data.length === 0 ? (
          <p className="py-6 text-center text-muted-foreground">{t('workspace.form.empty')}</p>
        ) : (
          <ul className="divide-y divide-border">
            {fields.data.map((field) => (
              <FieldRow key={field.id} field={field} documentsById={documentsById} onChanged={fields.reload} />
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  )
}

function FieldRow({
  field,
  documentsById,
  onChanged,
}: {
  field: CaseField
  documentsById: Map<number, CaseDocument>
  onChanged: () => Promise<void>
}) {
  const { t } = useTranslation()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function confirm() {
    setBusy(true)
    setError(null)
    try {
      await confirmField(field.id)
      await onChanged()
    } catch (err) {
      setError(t('workspace.form.confirmError', { detail: err instanceof Error ? err.message : String(err) }))
    } finally {
      setBusy(false)
    }
  }

  const outOfDate = field.status === 'out_of_date'
  return (
    <li className={cn('flex flex-col gap-2 py-3 sm:flex-row sm:items-start', outOfDate && '-mx-2 rounded-lg bg-destructive/5 px-2')}>
      <div className="min-w-0 flex-1">
        <p className="text-xs text-muted-foreground">{t(`fieldKeys.${field.field_key}`, { defaultValue: field.field_key })}</p>
        <p className="flex flex-wrap items-center gap-2 font-medium">
          {outOfDate && <TriangleAlert className="size-4 text-destructive" aria-hidden />}
          {field.value}
          <Badge
            variant={STATUS_VARIANT[field.status]}
            className={field.status === 'unconfirmed' ? 'text-card-foreground' : undefined}
          >
            {t(`a2ui.fieldStatus.${field.status}`)}
          </Badge>
          {field.clean && (
            <span className="text-xs font-normal text-muted-foreground">
              {t('workspace.form.matches', { count: field.sources.length })}
            </span>
          )}
        </p>
        {field.sources.map((source) => {
          const document = documentsById.get(source.document_id)
          return (
            <SourceLine
              key={source.id}
              source={{
                document: document ? t(`docTypes.${document.doc_type}`) : t('workspace.form.document', { id: source.document_id }),
                page: source.page ?? undefined,
                quote: source.quote ?? undefined,
              }}
            />
          )
        })}
        {error && (
          <p role="alert" className="text-xs text-destructive">
            {error}
          </p>
        )}
      </div>
      {field.status !== 'confirmed' && (
        <Button size="sm" disabled={busy} onClick={() => void confirm()}>
          <Check aria-hidden />
          {t('a2ui.caseField.confirm')}
        </Button>
      )}
    </li>
  )
}
