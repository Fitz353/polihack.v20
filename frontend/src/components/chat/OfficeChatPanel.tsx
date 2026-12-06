import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Bot, LoaderCircle, Send, SquarePen, Square, X } from 'lucide-react'

import { officeActions } from '@/a2ui/actions'
import { fromToolResults, useSurfaces } from '@/a2ui/useSurfaces'
import ApprovalCard from '@/components/chat/ApprovalCard'
import ChatThread from '@/components/chat/ChatThread'
import { useOfficeChat } from '@/components/chat/useOfficeChat'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { Textarea } from '@/components/ui/textarea'
import { newThreadId, threadIdFor } from '@/lib/officeAgent'

const SUGGESTIONS = ['blocking', 'conflicts', 'checks', 'draft'] as const

// The notary's chat with the office agent (product.md 5), docked beside every notary page. The agent works through
// its tools over AG-UI; a request to a client waits for the notary's approval here.
export default function OfficeChatPanel({ userId, onClose }: { userId: number; onClose: () => void }) {
  const { t } = useTranslation()
  const [threadId, setThreadId] = useState(() => threadIdFor(userId))

  return (
    <aside
      aria-label={t('chat.title')}
      className="fixed inset-0 z-40 flex flex-col border-sidebar-border bg-sidebar text-sidebar-foreground lg:sticky lg:top-0 lg:z-auto lg:h-svh lg:w-[26rem] lg:shrink-0 lg:border-l"
    >
      <header className="flex items-center gap-2 border-b border-sidebar-border px-4 py-3">
        <Bot className="size-5 text-primary" aria-hidden />
        <div className="min-w-0 flex-1">
          <h2 className="text-sm font-semibold">{t('chat.title')}</h2>
          <p className="text-xs text-sidebar-foreground/60">{t('chat.protocol')}</p>
        </div>
        <Button
          size="icon"
          variant="ghost"
          aria-label={t('chat.new')}
          title={t('chat.new')}
          className="text-sidebar-foreground hover:bg-sidebar-accent hover:text-sidebar-foreground"
          onClick={() => setThreadId(newThreadId(userId))}
        >
          <SquarePen aria-hidden />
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
      <Conversation key={threadId} threadId={threadId} />
    </aside>
  )
}

function Conversation({ threadId }: { threadId: string }) {
  const { t } = useTranslation()
  const chat = useOfficeChat(threadId)
  const surfaces = useSurfaces(fromToolResults(chat.messages), officeActions(t, chat.send))
  const [text, setText] = useState('')
  const end = useRef<HTMLDivElement>(null)
  const waiting = chat.approvals.length > 0
  const canSend = !chat.running && !chat.loading && !waiting && text.trim().length > 0
  // What a screen reader hears: only when a run ends (the last reply, or that an approval waits), not every delta.
  const lastReply = [...chat.messages]
    .reverse()
    .find((message) => message.role === 'assistant' && typeof message.content === 'string' && message.content)
  const announcement = chat.running
    ? t('chat.working')
    : waiting
      ? t('chat.approval.label')
      : typeof lastReply?.content === 'string'
        ? lastReply.content
        : ''

  useEffect(() => {
    end.current?.scrollIntoView?.({ block: 'end' })
  }, [chat.messages, chat.approvals, chat.running])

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
    <>
      <div className="flex-1 overflow-y-auto px-4 py-4">
        {chat.loading ? (
          <Skeleton className="h-20 bg-sidebar-accent" aria-label={t('dashboard.loading')} />
        ) : chat.messages.length === 0 ? (
          <div className="flex flex-col gap-2">
            <p className="text-sm text-sidebar-foreground/70">{t('chat.empty')}</p>
            {SUGGESTIONS.map((key) => (
              <button
                key={key}
                type="button"
                className="rounded-lg border border-sidebar-border px-3 py-2 text-left text-sm hover:bg-sidebar-accent"
                onClick={() => setText(t(`chat.suggestions.${key}`))}
              >
                {t(`chat.suggestions.${key}`)}
              </button>
            ))}
          </div>
        ) : (
          <ChatThread messages={chat.messages} running={chat.running} surfaces={surfaces} />
        )}
        <div className="mt-3 flex flex-col gap-3">
          {chat.approvals.map((approval) => (
            <ApprovalCard
              key={approval.call_id}
              approval={approval}
              decision={chat.decisions[approval.call_id]}
              busy={chat.running}
              onDecide={(confirmed) => void chat.decide(approval.call_id, confirmed)}
            />
          ))}
          {chat.running && (
            <p className="flex items-center gap-2 text-xs text-sidebar-foreground/70">
              <LoaderCircle className="size-3.5 animate-spin motion-reduce:animate-none" aria-hidden />
              {t('chat.working')}
              <Button
                size="sm"
                variant="ghost"
                className="ml-auto h-7 text-sidebar-foreground hover:bg-sidebar-accent hover:text-sidebar-foreground"
                onClick={chat.stop}
              >
                <Square aria-hidden />
                {t('chat.stop')}
              </Button>
            </p>
          )}
          {chat.error && (
            <p role="alert" className="rounded-lg border border-destructive/60 p-2 text-sm break-words text-destructive">
              {t('chat.error', { detail: chat.error })}
            </p>
          )}
        </div>
        <div ref={end} />
      </div>
      <p className="sr-only" aria-live="polite">
        {announcement}
      </p>
      <form onSubmit={submit} className="flex flex-col gap-2 border-t border-sidebar-border p-3">
        {waiting && <p className="text-xs text-sidebar-foreground/70">{t('chat.decideFirst')}</p>}
        <div className="flex items-end gap-2">
          <Textarea
            rows={2}
            value={text}
            aria-label={t('chat.input')}
            placeholder={t('chat.placeholder')}
            className="min-h-0 flex-1 resize-none border-sidebar-border bg-sidebar-accent text-sidebar-foreground placeholder:text-sidebar-foreground/50"
            onChange={(event) => setText(event.target.value)}
            onKeyDown={onKeyDown}
          />
          <Button type="submit" size="icon" aria-label={t('chat.send')} disabled={!canSend}>
            <Send aria-hidden />
          </Button>
        </div>
      </form>
    </>
  )
}
