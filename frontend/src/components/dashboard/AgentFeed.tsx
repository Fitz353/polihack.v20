import { useTranslation } from 'react-i18next'
import { Bot, MessageSquare, Plug, UserRound, type LucideIcon } from 'lucide-react'

import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import type { Actor, AgentAction } from '@/lib/api'
import { formatRelative } from '@/lib/format'
import type { Polled } from '@/lib/usePolling'

const SHOWN = 15

const ACTOR_ICONS: Record<Actor, LucideIcon> = {
  office_agent: Bot,
  client_assistant: MessageSquare,
  mcp_agent: Plug,
  notary: UserRound,
  seller: UserRound,
  buyer: UserRound,
}

// The live feed: what the agents did, newest first, polled while the page is open.
export default function AgentFeed({
  feed,
  caseNumbers,
  now,
}: {
  feed: Polled<AgentAction[]>
  caseNumbers: Map<number, string>
  now: Date
}) {
  const { t, i18n } = useTranslation()
  const actions = feed.data?.slice(0, SHOWN) ?? []
  const toolLabel = (tool: string) => t(`dashboard.feed.tool.${tool}`, { defaultValue: tool })

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-lg">
          {t('dashboard.feed.title')}
          <span className="ml-auto flex items-center gap-1.5 text-xs font-normal text-muted-foreground">
            <span className="relative flex size-2" aria-hidden>
              <span className="absolute inline-flex size-full animate-ping rounded-full bg-primary opacity-75 motion-reduce:animate-none" />
              <span className="relative inline-flex size-2 rounded-full bg-primary" />
            </span>
            {t('dashboard.feed.live')}
          </span>
        </CardTitle>
        <CardDescription>{t('dashboard.feed.description')}</CardDescription>
        {feed.error && (
          <p role="alert" className="text-xs text-destructive">
            {t('dashboard.feed.error', { detail: feed.error })}
          </p>
        )}
      </CardHeader>
      <CardContent>
        {/* Announces only a new latest action, not every "2 minutes ago" tick. */}
        <p className="sr-only" aria-live="polite">
          {actions[0] && t('dashboard.feed.latest', { action: toolLabel(actions[0].tool) })}
        </p>
        {feed.loading ? (
          <div className="flex flex-col gap-3" aria-label={t('dashboard.loading')}>
            {[0, 1, 2, 3].map((row) => (
              <Skeleton key={row} className="h-10" />
            ))}
          </div>
        ) : actions.length === 0 ? (
          !feed.error && <p className="py-6 text-center text-muted-foreground">{t('dashboard.feed.empty')}</p>
        ) : (
          <ol className="flex flex-col gap-3">
            {actions.map((action) => {
              const Icon = ACTOR_ICONS[action.actor]
              const caseLabel =
                action.case_id === null
                  ? null
                  : (caseNumbers.get(action.case_id) ?? t('dashboard.feed.case', { id: action.case_id }))
              return (
                <li key={action.id} className="flex gap-3">
                  <span className="mt-0.5 flex size-7 shrink-0 items-center justify-center rounded-full bg-muted text-muted-foreground">
                    <Icon className="size-3.5" aria-label={t(`dashboard.feed.actor.${action.actor}`)} />
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="text-sm">
                      {toolLabel(action.tool)}
                      {action.approval === 'pending' && (
                        <Badge className="ml-2 text-card-foreground" variant="outline">
                          {t('dashboard.feed.pending')}
                        </Badge>
                      )}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {t(`dashboard.feed.actor.${action.actor}`)}
                      {caseLabel && <> · <span className="font-mono">{caseLabel}</span></>} ·{' '}
                      <time dateTime={action.created_at}>{formatRelative(action.created_at, now, i18n.language)}</time>
                    </p>
                    {action.error && (
                      <p className="mt-0.5 line-clamp-2 text-xs break-words text-destructive" title={action.error}>
                        {action.error}
                      </p>
                    )}
                  </div>
                </li>
              )
            })}
          </ol>
        )}
      </CardContent>
    </Card>
  )
}
