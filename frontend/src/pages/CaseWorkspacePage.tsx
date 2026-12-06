import { useCallback } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, Navigate, useParams } from 'react-router'
import { ArrowLeft } from 'lucide-react'

import CaseFormTab from '@/components/case/CaseFormTab'
import CaseStatusBadge from '@/components/case/CaseStatusBadge'
import DocumentsTab from '@/components/case/DocumentsTab'
import LoadError from '@/components/case/LoadError'
import { Card, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { getCase, type Case } from '@/lib/api'
import { formatAppointment } from '@/lib/format'
import { pillItem, pillTrack } from '@/lib/pill'
import { usePolling } from '@/lib/usePolling'
import { cn } from '@/lib/utils'

const TABS = ['documents', 'form', 'findings', 'requests', 'draft'] as const
type Tab = (typeof TABS)[number]

// The notary's case workspace (docs/product.md 4.2). The tab is part of the URL, so it survives a refresh.
export default function CaseWorkspacePage() {
  const { t } = useTranslation()
  const params = useParams()
  const caseId = Number(params.caseId)
  const tab = (params.tab ?? 'documents') as Tab
  const loadCase = useCallback(() => getCase(caseId), [caseId])
  const caseFile = usePolling(loadCase, 15_000)

  if (!TABS.includes(tab)) return <Navigate to={`/cases/${caseId}`} replace />

  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-6">
      <Link to="/cases" className="flex w-fit items-center gap-1.5 text-sm text-foreground/70 hover:text-foreground">
        <ArrowLeft className="size-4" aria-hidden />
        {t('pages.cases.title')}
      </Link>

      {caseFile.data ? (
        <CaseHeader caseFile={caseFile.data} />
      ) : caseFile.loading ? (
        <Skeleton className="h-16 w-80 bg-sidebar-accent" aria-label={t('dashboard.loading')} />
      ) : (
        <LoadError
          title={t('workspace.loadError')}
          error={caseFile.error ?? ''}
          onRetry={() => void caseFile.reload()}
        />
      )}

      {caseFile.data && (
        <>
          <nav aria-label={t('workspace.tabs.label')} className={cn(pillTrack, 'w-fit max-w-full overflow-x-auto bg-sidebar')}>
            {TABS.map((name) => (
              <Link
                key={name}
                to={`/cases/${caseId}/${name}`}
                className={pillItem(name === tab, 'px-4')}
                aria-current={name === tab ? 'page' : undefined}
              >
                {t(`workspace.tabs.${name}`)}
              </Link>
            ))}
          </nav>
          {tab === 'documents' && <DocumentsTab caseId={caseId} />}
          {tab === 'form' && <CaseFormTab caseId={caseId} />}
          {(tab === 'findings' || tab === 'requests' || tab === 'draft') && (
            <Card>
              <CardHeader>
                <CardTitle>{t('pages.notBuilt')}</CardTitle>
                <CardDescription>{t(`workspace.coming.${tab}`)}</CardDescription>
              </CardHeader>
            </Card>
          )}
        </>
      )}
    </div>
  )
}

function CaseHeader({ caseFile }: { caseFile: Case }) {
  const { t, i18n } = useTranslation()
  return (
    <header className="flex flex-col gap-1">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="font-mono text-2xl font-semibold">{caseFile.number}</h1>
        <CaseStatusBadge status={caseFile.status} onNavy />
      </div>
      <p className="text-sm text-foreground/80">
        {caseFile.appointment_at
          ? t('workspace.appointment', { when: formatAppointment(caseFile.appointment_at, i18n.language) })
          : t('dashboard.upcoming.noTime')}
        {caseFile.parties.map((party) => (
          <span key={party.user_id}>
            {' · '}
            {party.display_name} ({t(`docParties.${party.party_role}`)})
          </span>
        ))}
      </p>
      <p className="text-sm text-foreground/70">{caseFile.reason}</p>
    </header>
  )
}
