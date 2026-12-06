import { useCallback, useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Bot, Send, UserRound } from 'lucide-react'

import LoadError from '@/components/case/LoadError'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { NativeSelect, NativeSelectOption } from '@/components/ui/native-select'
import { Skeleton } from '@/components/ui/skeleton'
import { Textarea } from '@/components/ui/textarea'
import {
  createRequest,
  DOC_TYPES,
  documentFileUrl,
  getRequests,
  type Case,
  type DocRequest,
  type DocType,
  type RequestKind,
} from '@/lib/api'
import { formatAppointment } from '@/lib/format'
import { usePolling } from '@/lib/usePolling'

const EVERY_MS = 10_000
const STATUS_VARIANT = { open: 'outline', answered: 'secondary', cancelled: 'outline' } as const

// Requests to the clients (docs/product.md 3, step 5): from the notary or the office agent; the client (or their
// assistant, with their OK) answers with a text or a document.
export default function RequestsTab({ caseFile }: { caseFile: Case }) {
  const { t } = useTranslation()
  const requests = usePolling(useCallback(() => getRequests(caseFile.id), [caseFile.id]), EVERY_MS)
  const names = new Map(caseFile.parties.map((party) => [party.user_id, party.display_name]))

  return (
    <div className="grid gap-6 lg:grid-cols-5">
      <div className="lg:col-span-3">
        {requests.data || requests.loading ? (
          <Card>
            <CardHeader>
              <CardTitle className="text-lg">{t('workspace.requests.title')}</CardTitle>
              <CardDescription>{t('workspace.requests.description')}</CardDescription>
              {requests.error && (
                <p role="alert" className="text-xs text-destructive">
                  {t('dashboard.refreshError', { detail: requests.error })}
                </p>
              )}
            </CardHeader>
            <CardContent>
              {!requests.data ? (
                <Skeleton className="h-16" aria-label={t('dashboard.loading')} />
              ) : requests.data.length === 0 ? (
                <p className="py-6 text-center text-muted-foreground">{t('workspace.requests.empty')}</p>
              ) : (
                <ul className="divide-y divide-border">
                  {requests.data.map((request) => (
                    <RequestRow key={request.id} request={request} to={names.get(request.to_user_id)} />
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>
        ) : (
          <LoadError title={t('workspace.requests.loadError')} error={requests.error ?? ''} onRetry={() => void requests.reload()} />
        )}
      </div>
      <div className="lg:col-span-2">
        <NewRequestForm caseFile={caseFile} onCreated={requests.reload} />
      </div>
    </div>
  )
}

function RequestRow({ request, to }: { request: DocRequest; to: string | undefined }) {
  const { t, i18n } = useTranslation()
  const overdue = request.status === 'open' && request.due_at !== null && new Date(request.due_at) < new Date()
  const ByIcon = request.created_by_actor === 'office_agent' ? Bot : UserRound
  return (
    <li className="flex flex-col gap-1 py-3">
      <p className="flex flex-wrap items-center gap-2">
        <span className="font-medium">
          {request.kind === 'document' && request.doc_type
            ? t(`docTypes.${request.doc_type}`)
            : t('workspace.requests.kind.clarification')}
        </span>
        <Badge
          variant={STATUS_VARIANT[request.status]}
          className={STATUS_VARIANT[request.status] === 'outline' ? 'text-card-foreground' : undefined}
        >
          {t(`workspace.requests.status.${request.status}`)}
        </Badge>
        {overdue && <Badge variant="destructive">{t('workspace.requests.overdue')}</Badge>}
      </p>
      <p className="text-sm">{request.message}</p>
      <p className="flex flex-wrap items-center gap-x-2 text-xs text-muted-foreground">
        <span>{t('workspace.requests.to', { name: to ?? t('workspace.requests.user', { id: request.to_user_id }) })}</span>
        <span aria-hidden>·</span>
        <span className="inline-flex items-center gap-1">
          <ByIcon className="size-3" aria-hidden />
          {t(`dashboard.feed.actor.${request.created_by_actor}`)}
        </span>
        {request.due_at && (
          <>
            <span aria-hidden>·</span>
            <span>{t('workspace.requests.due', { when: formatAppointment(request.due_at, i18n.language) })}</span>
          </>
        )}
      </p>
      {request.status === 'answered' && (
        <p className="rounded-lg bg-muted/60 p-2 text-sm">
          {request.answer_text}
          {request.answer_document_id !== null && (
            <a
              href={documentFileUrl(request.answer_document_id)}
              target="_blank"
              rel="noreferrer"
              className="ml-1 underline underline-offset-2"
            >
              {t('workspace.requests.answerDocument')}
            </a>
          )}
        </p>
      )}
    </li>
  )
}

function NewRequestForm({ caseFile, onCreated }: { caseFile: Case; onCreated: () => Promise<void> }) {
  const { t } = useTranslation()
  const [to, setTo] = useState<number | null>(caseFile.parties[0]?.user_id ?? null)
  const [kind, setKind] = useState<RequestKind>('document')
  const [docType, setDocType] = useState<DocType>('fiscal_certificate')
  const [message, setMessage] = useState('')
  const [due, setDue] = useState('')
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState<{ kind: 'ok' | 'error'; text: string } | null>(null)

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (to === null || !message.trim()) {
      setResult({ kind: 'error', text: t('workspace.requests.form.required') })
      return
    }
    setBusy(true)
    setResult(null)
    try {
      await createRequest(caseFile.id, {
        to_user_id: to,
        kind,
        doc_type: kind === 'document' ? docType : null,
        message: message.trim(),
        // End of the chosen day, in the browser's time zone.
        due_at: due ? new Date(`${due}T23:59:00`).toISOString() : null,
      })
      setMessage('')
      setDue('')
      setResult({ kind: 'ok', text: t('workspace.requests.form.sent') })
      await onCreated()
    } catch (err) {
      setResult({
        kind: 'error',
        text: t('workspace.requests.form.error', { detail: err instanceof Error ? err.message : String(err) }),
      })
    } finally {
      setBusy(false)
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg">{t('workspace.requests.form.title')}</CardTitle>
        <CardDescription>{t('workspace.requests.form.description')}</CardDescription>
      </CardHeader>
      <CardContent>
        {caseFile.parties.length === 0 ? (
          <p className="text-sm text-muted-foreground">{t('workspace.requests.form.noParties')}</p>
        ) : (
          <form className="flex flex-col gap-3" onSubmit={(event) => void submit(event)}>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="request-to">{t('workspace.requests.form.to')}</Label>
              <NativeSelect id="request-to" className="w-full" value={to ?? ''} onChange={(event) => setTo(Number(event.target.value))}>
                {caseFile.parties.map((party) => (
                  <NativeSelectOption key={party.user_id} value={party.user_id}>
                    {party.display_name} ({t(`docParties.${party.party_role}`)})
                  </NativeSelectOption>
                ))}
              </NativeSelect>
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="request-kind">{t('workspace.requests.form.kind')}</Label>
              <NativeSelect id="request-kind" className="w-full" value={kind} onChange={(event) => setKind(event.target.value as RequestKind)}>
                <NativeSelectOption value="document">{t('workspace.requests.kind.document')}</NativeSelectOption>
                <NativeSelectOption value="clarification">{t('workspace.requests.kind.clarification')}</NativeSelectOption>
              </NativeSelect>
            </div>
            {kind === 'document' && (
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="request-doc">{t('workspace.upload.type')}</Label>
                <NativeSelect id="request-doc" className="w-full" value={docType} onChange={(event) => setDocType(event.target.value as DocType)}>
                  {DOC_TYPES.map((type) => (
                    <NativeSelectOption key={type} value={type}>
                      {t(`docTypes.${type}`)}
                    </NativeSelectOption>
                  ))}
                </NativeSelect>
              </div>
            )}
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="request-message">{t('workspace.requests.form.message')}</Label>
              <Textarea id="request-message" rows={3} value={message} onChange={(event) => setMessage(event.target.value)} />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="request-due">{t('workspace.requests.form.due')}</Label>
              <Input id="request-due" type="date" value={due} onChange={(event) => setDue(event.target.value)} />
            </div>
            <div className="flex flex-wrap items-center gap-3">
              <Button type="submit" disabled={busy}>
                <Send aria-hidden />
                {t('workspace.requests.form.send')}
              </Button>
              {result && (
                <p
                  role={result.kind === 'error' ? 'alert' : 'status'}
                  className={result.kind === 'error' ? 'text-sm text-destructive' : 'text-sm text-muted-foreground'}
                >
                  {result.text}
                </p>
              )}
            </div>
          </form>
        )}
      </CardContent>
    </Card>
  )
}
