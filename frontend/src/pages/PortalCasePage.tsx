import { useCallback } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router'
import { ArrowLeft } from 'lucide-react'

import LoadError from '@/components/case/LoadError'
import CaseStatusBadge from '@/components/case/CaseStatusBadge'
import FactsCard from '@/components/portal/FactsCard'
import MessagesCard from '@/components/portal/MessagesCard'
import NeededCard from '@/components/portal/NeededCard'
import { Skeleton } from '@/components/ui/skeleton'
import { getCase, getChecklist } from '@/lib/api'
import { formatAppointment } from '@/lib/format'
import { useSession } from '@/lib/session'
import { usePolling } from '@/lib/usePolling'

// One case, as the seller or buyer sees it: what is still needed from them, the office's messages, their answers.
export default function PortalCasePage() {
  const { t, i18n } = useTranslation()
  const session = useSession()
  const caseId = Number(useParams().caseId)
  const caseFile = usePolling(useCallback(() => getCase(caseId), [caseId]), 30_000)
  const checklist = usePolling(useCallback(() => getChecklist(caseId), [caseId]), 15_000)
  const role = session.status === 'signedIn' ? session.user.role : null

  return (
    <div className="mx-auto flex max-w-4xl flex-col gap-6">
      <Link to="/portal" className="flex w-fit items-center gap-1.5 text-sm text-foreground/70 hover:text-foreground">
        <ArrowLeft className="size-4" aria-hidden />
        {t('pages.portal.title')}
      </Link>

      {caseFile.data ? (
        <header className="flex flex-col gap-1">
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="font-mono text-2xl font-semibold">{caseFile.data.number}</h1>
            <CaseStatusBadge status={caseFile.data.status} onNavy />
          </div>
          <p className="text-sm text-foreground/80">
            {caseFile.data.appointment_at
              ? t('workspace.appointment', { when: formatAppointment(caseFile.data.appointment_at, i18n.language) })
              : t('dashboard.upcoming.noTime')}
          </p>
          {caseFile.error && (
            <p role="alert" className="text-sm text-destructive">
              {t('dashboard.refreshError', { detail: caseFile.error })}
            </p>
          )}
        </header>
      ) : caseFile.loading ? (
        <Skeleton className="h-16 w-80 bg-sidebar-accent" aria-label={t('dashboard.loading')} />
      ) : (
        <LoadError title={t('workspace.loadError')} error={caseFile.error ?? ''} onRetry={() => void caseFile.reload()} />
      )}

      {caseFile.data && (role === 'seller' || role === 'buyer') && (
        <>
          <NeededCard caseId={caseId} role={role} checklist={checklist} />
          <MessagesCard caseId={caseId} role={role} onAnswered={checklist.reload} />
          <FactsCard
            caseFile={caseFile.data}
            role={role}
            onSaved={async () => {
              await Promise.all([caseFile.reload(), checklist.reload()])
            }}
          />
        </>
      )}
    </div>
  )
}
