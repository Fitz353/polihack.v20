import { useTranslation } from 'react-i18next'
import { CircleCheck, CircleDashed, ExternalLink } from 'lucide-react'

import UploadButton from '@/components/portal/UploadButton'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { documentFileUrl, type ChecklistItem, type PartyRole } from '@/lib/api'
import type { Polled } from '@/lib/usePolling'

const ORDER = { missing: 0, expired: 1, uploaded: 2 } as const

// The client's side of the checklist (theirs and their spouse's), what is still needed first (must-haves before
// the ones that can come later), each uploadable in place.
export default function NeededCard({
  caseId,
  role,
  checklist,
}: {
  caseId: number
  role: PartyRole
  checklist: Polled<ChecklistItem[]>
}) {
  const { t } = useTranslation()
  const mine = (checklist.data ?? [])
    .filter((item) => item.from_party === role || item.from_party === `${role}_spouse`)
    .sort((a, b) => ORDER[a.status] - ORDER[b.status] || Number(a.phase === 'later') - Number(b.phase === 'later'))
  const open = mine.filter((item) => item.status !== 'uploaded').length

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg">{t('portal.needed.title')}</CardTitle>
        <CardDescription>
          {checklist.data ? (open > 0 ? t('portal.needed.open', { count: open }) : t('portal.needed.allDone')) : null}
        </CardDescription>
        {checklist.error && (
          <p role="alert" className="text-xs text-destructive">
            {t('dashboard.refreshError', { detail: checklist.error })}
          </p>
        )}
      </CardHeader>
      <CardContent>
        {!checklist.data ? (
          checklist.loading && <Skeleton className="h-24" aria-label={t('dashboard.loading')} />
        ) : mine.length === 0 ? (
          <p className="py-4 text-center text-muted-foreground">{t('portal.needed.empty')}</p>
        ) : (
          <ul className="divide-y divide-border">
            {mine.map((item) => {
              const done = item.status === 'uploaded'
              const Icon = done ? CircleCheck : CircleDashed
              const name = t(`docTypes.${item.doc_type}`)
              return (
                <li key={`${item.doc_type}-${item.from_party}`} className="flex flex-wrap items-center gap-3 py-3">
                  <Icon className={done ? 'size-5 text-muted-foreground' : 'size-5 text-primary'} aria-hidden />
                  <div className="min-w-0 flex-1">
                    <p className="font-medium">{name}</p>
                    <p className="text-xs text-muted-foreground">
                      {item.from_party !== role && `${t(`docParties.${item.from_party}`)} · `}
                      {item.phase === 'later' ? t('portal.needed.later') : t('portal.needed.beforeAppointment')}
                    </p>
                  </div>
                  {item.status === 'expired' && <Badge variant="destructive">{t('workspace.checklist.status.expired')}</Badge>}
                  {done && item.document_id !== null && (
                    <a
                      href={documentFileUrl(item.document_id)}
                      target="_blank"
                      rel="noreferrer"
                      className="flex items-center gap-1 text-sm underline-offset-2 hover:underline"
                    >
                      {t('workspace.documents.open')}
                      <ExternalLink className="size-3.5" aria-hidden />
                    </a>
                  )}
                  <UploadButton
                    caseId={caseId}
                    docType={item.doc_type}
                    party={item.from_party}
                    primary={!done}
                    text={done ? t('portal.needed.replaceShort') : t('portal.needed.uploadShort')}
                    label={done ? t('portal.needed.replace', { document: name }) : t('portal.needed.upload', { document: name })}
                    onUploaded={checklist.reload}
                  />
                </li>
              )
            })}
          </ul>
        )}
      </CardContent>
    </Card>
  )
}
