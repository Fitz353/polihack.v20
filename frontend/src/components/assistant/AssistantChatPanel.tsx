import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from 'react'
import { useTranslation } from 'react-i18next'
import {
  Building2,
  Check,
  CircleAlert,
  CircleCheck,
  CircleSlash,
  LoaderCircle,
  Paperclip,
  RefreshCw,
  Send,
  ShieldQuestion,
  Wrench,
  X,
} from 'lucide-react'

import SurfaceBlock from '@/a2ui/SurfaceBlock'
import { useSurfaces } from '@/a2ui/useSurfaces'
import { clientActions } from '@/components/assistant/clientActions'
import { useAssistantChat } from '@/components/assistant/useAssistantChat'
import ChatText from '@/components/chat/ChatText'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { Textarea } from '@/components/ui/textarea'
import type { AssistantChatMessage, AssistantPending, PartyRole } from '@/lib/api'
import { outlineOnCard } from '@/lib/pill'

const ICONS = { running: LoaderCircle, done: CircleCheck, error: CircleAlert, waiting: Wrench, rejected: CircleSlash }

// The seller's or buyer's chat with their own assistant (agent 2, product.md 2), docked beside the portal. The
// backend relays it over A2A as the logged-in client; the office's requests show up in the same conversation.
export default function AssistantChatPanel({ role, onClose }: { role: PartyRole; onClose: () => void }) {
  const { t, i18n } = useTranslation()
  const chat = useAssistantChat()
  const messages = chat.chat?.messages ?? []
  const pending = chat.chat?.pending ?? null
  const surfaces = useSurfaces(
    (id) => messages.find((m) => m.id === id)?.a2ui ?? null,
    clientActions(t, role, i18n.language, () => void chat.reload()),
  )
  const [text, setText] = useState('')
  const end = useRef<HTMLDivElement>(null)
  const canSend = !chat.busy && !pending && text.trim().length > 0

  useEffect(() => {
    end.current?.scrollIntoView?.({ block: 'end' })
  }, [chat.chat, chat.sending])

  function submit(event?: FormEvent) {
    event?.preventDefault()
    if (!canSend) return
    const sent = text.trim()
    setText('')
    void chat.send(sent)
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === 'Enter' && !event.shiftKey) submit(event)
  }

  return (
    <aside
      aria-label={t('assistant.title')}
      className="fixed inset-0 z-40 flex flex-col border-sidebar-border bg-sidebar text-sidebar-foreground lg:sticky lg:top-0 lg:z-auto lg:h-svh lg:w-[26rem] lg:shrink-0 lg:border-l"
    >
      <header className="flex items-center gap-2 border-b border-sidebar-border px-4 py-3">
        <Paperclip className="size-5 text-primary" aria-hidden />
        <div className="min-w-0 flex-1">
          <h2 className="text-sm font-semibold">{t('assistant.title')}</h2>
          <p className="text-xs text-sidebar-foreground/60">{t('assistant.protocol')}</p>
        </div>
        <Button
          size="icon"
          variant="ghost"
          aria-label={t('assistant.refresh')}
          title={t('assistant.refresh')}
          disabled={chat.busy}
          className="text-sidebar-foreground hover:bg-sidebar-accent hover:text-sidebar-foreground"
          onClick={() => void chat.reload()}
        >
          <RefreshCw aria-hidden />
        </Button>
        <Button
          size="icon"
          variant="ghost"
          aria-label={t('chat.close')}
          className="text-sidebar-foreground hover:bg-sidebar-accent hover:text-sidebar-foreground"
          onClick={onClose}
        >
          <X aria-hidden />
        </Button>
      </header>

      <div className="flex-1 overflow-y-auto px-4 py-4">
        {chat.loading ? (
          <Skeleton className="h-20 bg-sidebar-accent" aria-label={t('dashboard.loading')} />
        ) : messages.length === 0 && !chat.sending ? (
          <p className="text-sm text-sidebar-foreground/70">{t('assistant.empty')}</p>
        ) : (
          <ol className="flex flex-col gap-3" role="log" aria-label={t('assistant.thread')}>
            {messages.map((message) => (
              <Line key={message.id} message={message} surfaces={surfaces} />
            ))}
            {chat.sending && (
              <li className="ml-8 self-end rounded-2xl rounded-br-sm bg-primary px-3 py-2 text-sm text-primary-foreground">
                {chat.sending}
              </li>
            )}
          </ol>
        )}
        <div className="mt-3 flex flex-col gap-3">
          {pending && <PendingCard pending={pending} busy={chat.busy} onDecide={(yes) => void chat.decide(yes)} />}
          {chat.busy && !chat.loading && (
            <p className="flex items-center gap-2 text-xs text-sidebar-foreground/70">
              <LoaderCircle className="size-3.5 animate-spin motion-reduce:animate-none" aria-hidden />
              {t('assistant.working')}
            </p>
          )}
          {chat.error && (
            <p role="alert" className="rounded-lg border border-destructive/60 p-2 text-sm break-words text-destructive">
              {t('assistant.error', { detail: chat.error })}
            </p>
          )}
        </div>
        <div ref={end} />
      </div>

      <form onSubmit={submit} className="flex flex-col gap-2 border-t border-sidebar-border p-3">
        {pending && <p className="text-xs text-sidebar-foreground/70">{t('assistant.decideFirst')}</p>}
        <div className="flex items-end gap-2">
          <Textarea
            rows={2}
            value={text}
            aria-label={t('assistant.input')}
            placeholder={t('assistant.placeholder')}
            className="min-h-0 flex-1 resize-none border-sidebar-border bg-sidebar-accent text-sidebar-foreground placeholder:text-sidebar-foreground/50"
            onChange={(event) => setText(event.target.value)}
            onKeyDown={onKeyDown}
          />
          <Button type="submit" size="icon" aria-label={t('chat.send')} disabled={!canSend}>
            <Send aria-hidden />
          </Button>
        </div>
      </form>
    </aside>
  )
}

function Line({ message, surfaces }: { message: AssistantChatMessage; surfaces: ReturnType<typeof useSurfaces> }) {
  const { t } = useTranslation()
  if (message.role === 'client') {
    return (
      <li className="ml-8 self-end rounded-2xl rounded-br-sm bg-primary px-3 py-2 text-sm text-primary-foreground">
        {message.text}
      </li>
    )
  }
  if (message.role === 'office') {
    return (
      <li className="flex gap-2 rounded-lg border border-sidebar-border px-3 py-2 text-xs text-sidebar-foreground/80">
        <Building2 className="mt-0.5 size-3.5 shrink-0" aria-hidden />
        <span>{t('assistant.fromOffice', { text: message.text })}</span>
      </li>
    )
  }
  if (message.tool) {
    const { tool } = message
    const Icon = ICONS[tool.status]
    const surface = surfaces.surface(message.id)
    return (
      <li className="mr-8 flex flex-col text-xs text-sidebar-foreground/70">
        <span className="flex items-center gap-1.5">
          <Icon className={`size-3.5 ${tool.status === 'error' ? 'text-destructive' : ''}`} aria-hidden />
          {t(`assistant.tool.${tool.name}`, { defaultValue: tool.name })}
          {(tool.status === 'waiting' || tool.status === 'rejected') && <span>· {t(`assistant.status.${tool.status}`)}</span>}
        </span>
        {tool.error && <span className="pl-5 break-words text-destructive">{tool.error}</span>}
        {surface?.model && (
          <div className="mt-1.5">
            <SurfaceBlock surface={surface.model} status={surface.status} />
          </div>
        )}
        {surface?.error && (
          <span role="alert" className="pl-5 break-words text-destructive">
            {t('a2ui.result.invalid', { detail: surface.error })}
          </span>
        )}
      </li>
    )
  }
  return (
    <li className="mr-8 rounded-2xl rounded-bl-sm bg-sidebar-accent px-3 py-2 text-sm text-sidebar-foreground">
      <ChatText text={message.text ?? ''} />
    </li>
  )
}

// The assistant paused before sending something to the office in the client's name: the client decides here.
function PendingCard({
  pending,
  busy,
  onDecide,
}: {
  pending: AssistantPending
  busy: boolean
  onDecide: (confirmed: boolean) => void
}) {
  const { t } = useTranslation()
  const answer = typeof pending.args.answer_text === 'string' ? pending.args.answer_text : null
  return (
    <section
      aria-label={t('assistant.pending.label')}
      className="flex flex-col gap-3 rounded-xl border border-primary/60 bg-card p-3 text-card-foreground"
    >
      <p className="flex items-center gap-2 text-sm font-medium">
        <ShieldQuestion className="size-4 text-primary" aria-hidden />
        {t(`assistant.pending.action.${pending.tool}`, {
          defaultValue: t('assistant.pending.generic', {
            tool: t(`assistant.tool.${pending.tool}`, { defaultValue: pending.tool }),
          }),
        })}
      </p>
      {answer !== null ? (
        <blockquote className="border-l-2 border-primary pl-2 text-sm italic">{answer}</blockquote>
      ) : (
        <pre className="overflow-x-auto rounded bg-muted p-2 text-xs">{JSON.stringify(pending.args, null, 2)}</pre>
      )}
      <div className="flex gap-2">
        <Button size="sm" disabled={busy} onClick={() => onDecide(true)}>
          <Check aria-hidden />
          {t('assistant.pending.send')}
        </Button>
        <Button size="sm" variant="outline" className={outlineOnCard} disabled={busy} onClick={() => onDecide(false)}>
          <X aria-hidden />
          {t('assistant.pending.dontSend')}
        </Button>
      </div>
    </section>
  )
}
