import { useCallback, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { ChevronDown, ExternalLink, FileText } from 'lucide-react'

import { SourceLine } from '@/a2ui/SourceLine'
import LoadError from '@/components/case/LoadError'
import UploadForm from '@/components/case/UploadForm'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import {
  documentFileUrl,
  getChecklist,
  getDocumentFields,
  getDocuments,
  type CaseDocument,
  type ChecklistItem,
} from '@/lib/api'
import { formatRelative } from '@/lib/format'
import { outlineOnCard } from '@/lib/pill'
import { usePolling } from '@/lib/usePolling'

// Polled, so a new version and what the agent read show up without a reload.
const EVERY_MS = 10_000

const CHECKLIST_VARIANT = { missing: 'destructive', uploaded: 'secondary', expired: 'destructive' } as const

export default function DocumentsTab({ caseId }: { caseId: number }) {
  const { t } = useTranslation()
  const checklist = usePolling(useCallback(() => getChecklist(caseId), [caseId]), EVERY_MS)
  const documents = usePolling(useCallback(() => getDocuments(caseId), [caseId]), EVERY_MS)

  // The backend lists every version; the notary works with the current one (older ones stay in the audit trail).
  const current = documents.data?.filter((document) => document.is_current) ?? []

  async function afterUpload() {
    await Promise.all([checklist.reload(), documents.reload()])
  }

  return (
    <div className="grid gap-6 lg:grid-cols-5">
      <div className="flex flex-col gap-6 lg:col-span-3">
        <Card>
          <CardHeader>
            <CardTitle className="text-lg">{t('workspace.documents.title')}</CardTitle>
            <CardDescription>{t('workspace.documents.description')}</CardDescription>
            {documents.error && documents.data && (
              <p role="alert" className="text-xs text-destructive">
                {t('dashboard.refreshError', { detail: documents.error })}
              </p>
            )}
          </CardHeader>
          <CardContent>
            {documents.data ? (
              current.length === 0 ? (
                <p className="py-6 text-center text-muted-foreground">{t('workspace.documents.empty')}</p>
              ) : (
                <ul className="divide-y divide-border">
                  {current.map((document) => (
                    <DocumentRow key={document.id} document={document} />
                  ))}
                </ul>
              )
            ) : documents.loading ? (
              <Skeleton className="h-12" aria-label={t('dashboard.loading')} />
            ) : (
              <p role="alert" className="text-sm text-destructive">
                {documents.error}
              </p>
            )}
          </CardContent>
        </Card>
        <UploadForm caseId={caseId} onUploaded={afterUpload} />
      </div>

      <div className="lg:col-span-2">
        {checklist.data || checklist.loading ? (
          <Card>
            <CardHeader>
              <CardTitle className="text-lg">{t('workspace.checklist.title')}</CardTitle>
              <CardDescription>{t('workspace.checklist.description')}</CardDescription>
              {checklist.data && checklist.error && (
                <p role="alert" className="text-xs text-destructive">
                  {t('dashboard.refreshError', { detail: checklist.error })}
                </p>
              )}
            </CardHeader>
            <CardContent>
              {checklist.data ? (
                <ul className="flex flex-col gap-2">
                  {checklist.data.map((item) => (
                    <ChecklistRow key={`${item.doc_type}-${item.from_party}`} item={item} />
                  ))}
                </ul>
              ) : (
                <Skeleton className="h-24" aria-label={t('dashboard.loading')} />
              )}
            </CardContent>
          </Card>
        ) : (
          <LoadError
            title={t('workspace.checklist.loadError')}
            error={checklist.error ?? ''}
            onRetry={() => void checklist.reload()}
          />
        )}
      </div>
    </div>
  )
}

function ChecklistRow({ item }: { item: ChecklistItem }) {
  const { t } = useTranslation()
  return (
    <li className="flex items-start justify-between gap-3 text-sm">
      <div className="min-w-0">
        <p>
          {item.document_id !== null ? (
            <a
              href={documentFileUrl(item.document_id)}
              target="_blank"
              rel="noreferrer"
              className="underline-offset-2 hover:underline"
            >
              {t(`docTypes.${item.doc_type}`)}
            </a>
          ) : (
            t(`docTypes.${item.doc_type}`)
          )}
        </p>
        <p className="text-xs text-muted-foreground">
          {t(`docParties.${item.from_party}`)}
          {item.phase === 'later' && ` · ${t('workspace.checklist.later')}`}
        </p>
      </div>
      <Badge variant={CHECKLIST_VARIANT[item.status]}>{t(`workspace.checklist.status.${item.status}`)}</Badge>
    </li>
  )
}

function DocumentRow({ document }: { document: CaseDocument }) {
  const { t, i18n } = useTranslation()
  const [open, setOpen] = useState(false)

  return (
    <li className="py-3">
      <div className="flex flex-wrap items-center gap-3">
        <span className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-accent text-accent-foreground">
          <FileText className="size-4" aria-hidden />
        </span>
        <div className="min-w-0 flex-1">
          <p className="font-medium">
            {t(`docTypes.${document.doc_type}`)}{' '}
            <span className="text-xs font-normal text-muted-foreground">
              {document.version > 1
                ? t('workspace.documents.versionOf', { version: document.version, count: document.version - 1 })
                : t('workspace.documents.version', { version: document.version })}
            </span>
          </p>
          <p className="truncate text-xs text-muted-foreground">
            {t(`docParties.${document.party}`)} · {document.filename} ·{' '}
            <time dateTime={document.created_at}>{formatRelative(document.created_at, new Date(), i18n.language)}</time>
          </p>
        </div>
        <div className="flex gap-2">
          <Button size="sm" variant="outline" className={outlineOnCard} aria-expanded={open} onClick={() => setOpen(!open)}>
            {t('workspace.documents.whatWasRead')}
            <ChevronDown className={open ? 'rotate-180' : undefined} aria-hidden />
          </Button>
          <Button size="sm" variant="outline" className={outlineOnCard} asChild>
            <a href={documentFileUrl(document.id)} target="_blank" rel="noreferrer">
              {t('workspace.documents.open')}
              <ExternalLink aria-hidden />
            </a>
          </Button>
        </div>
      </div>
      {open && <WhatWasRead document={document} />}
    </li>
  )
}

// Polled while open: right after an upload the agent is still reading, and its values appear here when it is done.
function WhatWasRead({ document }: { document: CaseDocument }) {
  const { t } = useTranslation()
  const fields = usePolling(useCallback(() => getDocumentFields(document.id), [document.id]), EVERY_MS)

  return (
    <div className="mt-3 ml-11 rounded-lg bg-muted/60 p-3">
      {fields.error && (
        <p role="alert" className="text-sm text-destructive">
          {t('workspace.documents.fieldsError', { detail: fields.error })}
        </p>
      )}
      {fields.data === null ? (
        fields.loading && <Skeleton className="h-8" aria-label={t('dashboard.loading')} />
      ) : fields.data.length === 0 ? (
        <p className="text-sm text-muted-foreground">{t('workspace.documents.nothingRead')}</p>
      ) : (
        <dl className="flex flex-col gap-2">
          {fields.data.map((field) => (
            <div key={field.id}>
              <dt className="text-xs text-muted-foreground">
                {t(`fieldKeys.${field.field_key}`, { defaultValue: field.field_key })}
              </dt>
              <dd className="font-medium">{field.value}</dd>
              {(field.page !== null || field.quote) && (
                <dd>
                  <SourceLine
                    source={{
                      document: t(`docTypes.${document.doc_type}`),
                      page: field.page ?? undefined,
                      quote: field.quote ?? undefined,
                    }}
                  />
                </dd>
              )}
            </div>
          ))}
        </dl>
      )}
    </div>
  )
}
