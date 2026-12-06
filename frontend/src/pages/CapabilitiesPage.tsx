import { useTranslation } from 'react-i18next'

import LoadError from '@/components/case/LoadError'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { getCapabilities, type Rule } from '@/lib/api'
import { outlineOnCard } from '@/lib/pill'
import { usePolling } from '@/lib/usePolling'

// Who may do what, people and agents, straight from the permission policy (GET /api/capabilities): an agent never
// gets more rights than the person it acts for (TEAM_PLAN 3.3).
const ACTORS = ['notary', 'seller', 'buyer', 'office_agent', 'client_assistant', 'mcp_agent'] as const
const RULE_VARIANT = { allowed: 'default', needs_approval: 'secondary', user_only: 'outline', denied: 'destructive' } as const

export default function CapabilitiesPage() {
  const { t } = useTranslation()
  const table = usePolling(getCapabilities, 60_000)

  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-6">
      <h1 className="text-2xl font-semibold">{t('capabilities.title')}</h1>
      {table.data ? (
        <Card>
          <CardHeader>
            <CardTitle className="text-lg">{t('capabilities.subtitle')}</CardTitle>
            <CardDescription>{t('capabilities.description')}</CardDescription>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            {table.data.length === 0 ? (
              <p className="py-6 text-center text-muted-foreground">{t('capabilities.empty')}</p>
            ) : (
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-border text-left text-xs text-muted-foreground">
                    <th scope="col" className="py-2 pr-4 font-medium">
                      {t('capabilities.capability')}
                    </th>
                    {ACTORS.map((actor) => (
                      <th key={actor} scope="col" className="px-2 py-2 font-medium">
                        {t(`capabilities.actor.${actor}`)}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {table.data.map((row) => (
                    <tr key={row.capability}>
                      <th scope="row" className="py-2 pr-4 text-left font-normal">
                        {t(`capabilities.capabilityName.${row.capability}`, { defaultValue: row.capability })}
                      </th>
                      {ACTORS.map((actor) => (
                        <td key={actor} className="px-2 py-2">
                          <RuleBadge rule={row.rules[actor]} />
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            {table.error && (
              <p role="alert" className="mt-3 text-xs text-destructive">
                {t('dashboard.refreshError', { detail: table.error })}
              </p>
            )}
          </CardContent>
        </Card>
      ) : table.loading ? (
        <Skeleton className="h-96" aria-label={t('dashboard.loading')} />
      ) : (
        <LoadError title={t('capabilities.loadError')} error={table.error ?? ''} onRetry={() => void table.reload()} />
      )}
    </div>
  )
}

function RuleBadge({ rule }: { rule: Rule | undefined }) {
  const { t } = useTranslation()
  if (!rule) return <span className="text-muted-foreground">—</span>
  const variant = RULE_VARIANT[rule]
  return (
    <Badge variant={variant} className={variant === 'outline' ? outlineOnCard : undefined}>
      {t(`capabilities.rule.${rule}`)}
    </Badge>
  )
}
