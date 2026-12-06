import { useTranslation } from 'react-i18next'
import { Check, ShieldQuestion, X } from 'lucide-react'

import { Button } from '@/components/ui/button'
import type { PendingApproval } from '@/lib/api'
import { outlineOnCard } from '@/lib/pill'

// A tool call the office agent paused for the notary (AG-UI interrupt). For a request to a client it shows exactly
// what the client will get; anything else shows its arguments as they are.
export default function ApprovalCard({
  approval,
  decision,
  busy,
  onDecide,
}: {
  approval: PendingApproval
  decision: boolean | undefined
  busy: boolean
  onDecide: (confirmed: boolean) => void
}) {
  const { t } = useTranslation()
  const args = approval.args
  const isRequest = approval.tool === 'create_request'
  const str = (key: string) => (typeof args[key] === 'string' ? (args[key] as string) : null)

  return (
    <section
      aria-label={t('chat.approval.label')}
      className="flex flex-col gap-3 rounded-xl border border-primary/60 bg-card p-3 text-card-foreground"
    >
      <p className="flex items-center gap-2 text-sm font-medium">
        <ShieldQuestion className="size-4 text-primary" aria-hidden />
        {t(`chat.approval.action.${approval.tool}`, {
          defaultValue: t('chat.approval.generic', {
            tool: t(`dashboard.feed.tool.${approval.tool}`, { defaultValue: approval.tool }),
          }),
        })}
      </p>
      {isRequest ? (
        <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
          <dt className="text-muted-foreground">{t('chat.approval.to')}</dt>
          <dd>
            {t('chat.approval.party', {
              party: t(`docParties.${str('party') ?? ''}`, { defaultValue: str('party') ?? '' }),
              case: String(args.case_id ?? ''),
            })}
          </dd>
          <dt className="text-muted-foreground">{t('chat.approval.asks')}</dt>
          <dd>
            {str('kind') === 'document' && str('doc_type')
              ? t(`docTypes.${str('doc_type')}`, { defaultValue: str('doc_type') ?? '' })
              : t('chat.approval.question')}
          </dd>
          <dt className="text-muted-foreground">{t('chat.approval.message')}</dt>
          <dd>
            <blockquote className="border-l-2 border-primary pl-2 italic">{str('message')}</blockquote>
          </dd>
        </dl>
      ) : (
        <pre className="overflow-x-auto rounded bg-muted p-2 text-xs">{JSON.stringify(args, null, 2)}</pre>
      )}
      {decision === undefined ? (
        <div className="flex gap-2">
          <Button size="sm" disabled={busy} onClick={() => onDecide(true)}>
            <Check aria-hidden />
            {t('chat.approval.approve')}
          </Button>
          <Button size="sm" variant="outline" className={outlineOnCard} disabled={busy} onClick={() => onDecide(false)}>
            <X aria-hidden />
            {t('chat.approval.reject')}
          </Button>
        </div>
      ) : (
        <p className="text-xs text-muted-foreground">
          {decision ? t('chat.approval.willApprove') : t('chat.approval.willReject')}
        </p>
      )}
    </section>
  )
}
