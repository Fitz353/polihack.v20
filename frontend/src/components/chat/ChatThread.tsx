import { useTranslation } from 'react-i18next'
import type { Message, ToolCall } from '@ag-ui/client'
import { CircleAlert, CircleCheck, CircleSlash, LoaderCircle, Wrench } from 'lucide-react'

import SurfaceBlock from '@/a2ui/SurfaceBlock'
import ChatText from '@/components/chat/ChatText'
import McpAppFrame from '@/components/chat/McpAppFrame'
import type { useSurfaces } from '@/a2ui/useSurfaces'
import { CONFIRMATION_TOOL } from '@/lib/officeAgent'

type ToolOutcome =
  | { kind: 'running' }
  | { kind: 'waiting' }
  | { kind: 'done' }
  | { kind: 'unfinished' }
  | { kind: 'error'; detail: string }

// ADK answers a paused call with this error until the notary decides.
const AWAITING = 'requires confirmation'

// A tool that opened an MCP App says which MCP tool to call for it: {"mcp_app": {"tool", "arguments"}}.
function mcpAppOf(callId: string, messages: Message[]): { tool: string; argsJson: string } | null {
  const result = messages.find((m) => m.role === 'tool' && m.toolCallId === callId)
  if (typeof result?.content !== 'string') return null
  try {
    const app = (JSON.parse(result.content) as { mcp_app?: { tool?: unknown; arguments?: unknown } }).mcp_app
    return typeof app?.tool === 'string' ? { tool: app.tool, argsJson: JSON.stringify(app.arguments ?? {}) } : null
  } catch {
    return null
  }
}

function outcome(call: ToolCall, messages: Message[], running: boolean): ToolOutcome {
  const results = messages.filter((m) => m.role === 'tool' && m.toolCallId === call.id)
  const last = results.at(-1)
  // No result and no run going: it was stopped or the run failed. Never shown as done.
  if (!last) return running ? { kind: 'running' } : { kind: 'unfinished' }
  const content = typeof last.content === 'string' ? last.content : ''
  try {
    const parsed = JSON.parse(content) as { error?: unknown }
    if (typeof parsed.error === 'string') {
      return parsed.error.includes(AWAITING) ? { kind: 'waiting' } : { kind: 'error', detail: parsed.error }
    }
  } catch {
    // A plain-text result is a result.
  }
  return { kind: 'done' }
}

// The conversation: the notary's messages, the agent's replies, and each tool the agent used with how it went.
// A tool that showed something (A2UI) has its surface under it.
export default function ChatThread({
  messages,
  running,
  surfaces,
}: {
  messages: Message[]
  running: boolean
  surfaces?: ReturnType<typeof useSurfaces>
}) {
  const { t } = useTranslation()

  return (
    <ol className="flex flex-col gap-3" role="log" aria-label={t('chat.thread')}>
      {messages.map((message) => {
        if (message.role === 'user') {
          return (
            <li key={message.id} className="ml-8 self-end rounded-2xl rounded-br-sm bg-primary px-3 py-2 text-sm text-primary-foreground">
              {typeof message.content === 'string' ? message.content : ''}
            </li>
          )
        }
        if (message.role !== 'assistant') return null
        const calls = (message.toolCalls ?? []).filter((call) => call.function.name !== CONFIRMATION_TOOL)
        return (
          <li key={message.id} className="mr-8 flex flex-col gap-1.5">
            {calls.map((call) => {
              const state = outcome(call, messages, running)
              const Icon = {
                running: LoaderCircle,
                waiting: Wrench,
                done: CircleCheck,
                unfinished: CircleSlash,
                error: CircleAlert,
              }[state.kind]
              const surface = surfaces?.surface(call.id)
              const app = state.kind === 'done' ? mcpAppOf(call.id, messages) : null
              return (
                <div key={call.id} className="flex flex-col text-xs text-sidebar-foreground/70">
                  <span className="flex items-center gap-1.5">
                    <Icon
                      className={`size-3.5 ${state.kind === 'running' ? 'animate-spin motion-reduce:animate-none' : ''} ${state.kind === 'error' ? 'text-destructive' : ''}`}
                      aria-hidden
                    />
                    {t(`dashboard.feed.tool.${call.function.name}`, { defaultValue: call.function.name })}
                    {state.kind === 'waiting' && <span>· {t('chat.tool.waiting')}</span>}
                    {state.kind === 'unfinished' && <span>· {t('chat.tool.unfinished')}</span>}
                  </span>
                  {state.kind === 'error' && <span className="pl-5 break-words text-destructive">{state.detail}</span>}
                  {surface?.model && (
                    <div className="mt-1.5">
                      <SurfaceBlock surface={surface.model} status={surface.status} />
                    </div>
                  )}
                  {app && (
                    <div className="mt-1.5">
                      <McpAppFrame tool={app.tool} argsJson={app.argsJson} />
                    </div>
                  )}
                  {surface?.error && (
                    <span role="alert" className="pl-5 break-words text-destructive">
                      {t('a2ui.result.invalid', { detail: surface.error })}
                    </span>
                  )}
                </div>
              )
            })}
            {typeof message.content === 'string' && message.content && (
              <div className="rounded-2xl rounded-bl-sm bg-sidebar-accent px-3 py-2 text-sm text-sidebar-foreground">
                <ChatText text={message.content} />
              </div>
            )}
          </li>
        )
      })}
    </ol>
  )
}
