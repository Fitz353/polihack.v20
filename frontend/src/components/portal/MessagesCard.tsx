import { useCallback, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Bot, Send, UserRound } from 'lucide-react'

import UploadButton from '@/components/portal/UploadButton'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Label } from '@/components/ui/label'
import { Skeleton } from '@/components/ui/skeleton'
import { Textarea } from '@/components/ui/textarea'
import { answerRequest, getRequests, type DocRequest, type PartyRole } from '@/lib/api'
import { formatAppointment } from '@/lib/format'
import { usePolling } from '@/lib/usePolling'

// The office's requests addressed to this client (the backend shows them only theirs); each answered once,
// with a text or with a document they upload here.
export default function MessagesCard({
  caseId,
  role,
  onAnswered,
}: {
  caseId: number
  role: PartyRole
  onAnswered: () => Promise<void>
}) {
  const { t } = useTranslation()
  const requests = usePolling(useCallback(() => getRequests(caseId), [caseId]), 10_000)

  async function answered() {
    await Promise.all([requests.reload(), onAnswered()])
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg">{t('portal.messages.title')}</CardTitle>
        <CardDescription>{t('portal.messages.description')}</CardDescription>
        {requests.error && (
          <p role="alert" className="text-xs text-destructive">
            {t('dashboard.refreshError', { detail: requests.error })}
          </p>
        )}
      </CardHeader>
      <CardContent>
        {!requests.data ? (
          requests.loading && <Skeleton className="h-16" aria-label={t('dashboard.loading')} />
        ) : requests.data.length === 0 ? (
          <p className="py-4 text-center text-muted-foreground">{t('portal.messages.empty')}</p>
        ) : (
          <ul className="flex flex-col gap-4">
            {requests.data.map((request) => (
              <Message key={request.id} request={request} caseId={caseId} role={role} onAnswered={answered} />
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  )
}

function Message({
  request,
  caseId,
  role,
  onAnswered,
}: {
  request: DocRequest
  caseId: number
  role: PartyRole
  onAnswered: () => Promise<void>
}) {
  const { t, i18n } = useTranslation()
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  // A document that was uploaded but whose answer failed: a retry sends it again, without a second upload.
  const [unsentDocumentId, setUnsentDocumentId] = useState<number | null>(null)
  const From = request.created_by_actor === 'office_agent' ? Bot : UserRound
  const fieldId = `reply-${request.id}`

  async function send(answer: { answer_text: string | null; answer_document_id: number | null }) {
    setBusy(true)
    setError(null)
    try {
      await answerRequest(request.id, answer)
      setText('')
      setUnsentDocumentId(null)
      await onAnswered()
    } catch (err) {
      const detail = err instanceof Error ? err.message : String(err)
      setUnsentDocumentId(answer.answer_document_id)
      setError(t(answer.answer_document_id ? 'portal.messages.uploadedNotSent' : 'portal.messages.error', { detail }))
    } finally {
      setBusy(false)
    }
  }

  return (
    <li className="flex flex-col gap-2 rounded-lg border border-border p-3">
      <p className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
        <From className="size-3.5" aria-hidden />
        {t(`portal.messages.from.${request.created_by_actor === 'office_agent' ? 'agent' : 'notary'}`)}
        {request.due_at && <span>· {t('workspace.requests.due', { when: formatAppointment(request.due_at, i18n.language) })}</span>}
        {request.status === 'answered' && <Badge variant="secondary">{t('workspace.requests.status.answered')}</Badge>}
      </p>
      <p>{request.message}</p>
      {request.status === 'answered' ? (
        <p className="rounded-lg bg-muted/60 p-2 text-sm">
          {request.answer_text ?? t('portal.messages.sentDocument')}
        </p>
      ) : request.status === 'open' ? (
        <div className="flex flex-col gap-2">
          <Label htmlFor={fieldId}>{t('portal.messages.reply')}</Label>
          <Textarea id={fieldId} rows={2} value={text} onChange={(event) => setText(event.target.value)} />
          <div className="flex flex-wrap items-center gap-2">
            <Button size="sm" disabled={busy || !text.trim()} onClick={() => void send({ answer_text: text.trim(), answer_document_id: null })}>
              <Send aria-hidden />
              {t('portal.messages.send')}
            </Button>
            {request.kind === 'document' && request.doc_type && (
              <UploadButton
                caseId={caseId}
                docType={request.doc_type}
                party={role}
                label={t('portal.messages.sendDocument', { document: t(`docTypes.${request.doc_type}`) })}
                onUploaded={(document) => send({ answer_text: null, answer_document_id: document.id })}
              />
            )}
          </div>
          {error && (
            <div className="flex flex-wrap items-center gap-2">
              <p role="alert" className="text-xs text-destructive">
                {error}
              </p>
              {unsentDocumentId !== null && (
                <Button
                  size="sm"
                  variant="outline"
                  disabled={busy}
                  onClick={() => void send({ answer_text: null, answer_document_id: unsentDocumentId })}
                >
                  {t('dashboard.retry')}
                </Button>
              )}
            </div>
          )}
        </div>
      ) : null}
    </li>
  )
}
