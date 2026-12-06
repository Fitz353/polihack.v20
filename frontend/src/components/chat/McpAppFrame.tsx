import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'

import { Skeleton } from '@/components/ui/skeleton'
import { openMcpApp, type McpToolResult } from '@/lib/mcp'

// The MCP Apps protocol version this host speaks (ext-apps spec 2026-01-26).
const PROTOCOL = '2026-01-26'

type State = { kind: 'loading' } | { kind: 'error'; text: string } | { kind: 'ready'; html: string; result: McpToolResult }
type RpcMessage = { jsonrpc?: string; id?: number | string; method?: string; params?: { height?: number } }

// An MCP App inside the chat (TEAM_PLAN 3.3): the tool's own UI, from its ui:// resource, in an iframe with no access to
// our page (sandbox without allow-same-origin: an opaque origin, no cookies, no DOM). We are its host: we answer its
// ui/initialize, then send it the tool's input and result over postMessage, and size it to what it reports.
export default function McpAppFrame({ tool, argsJson }: { tool: string; argsJson: string }) {
  const { t, i18n } = useTranslation()
  const [state, setState] = useState<State>({ kind: 'loading' })
  const [height, setHeight] = useState(180)
  const frame = useRef<HTMLIFrameElement>(null)

  useEffect(() => {
    let active = true
    openMcpApp(tool, JSON.parse(argsJson) as object).then(
      (opened) => active && setState({ kind: 'ready', ...opened }),
      (err: unknown) => active && setState({ kind: 'error', text: err instanceof Error ? err.message : String(err) }),
    )
    return () => {
      active = false
    }
  }, [tool, argsJson])

  useEffect(() => {
    if (state.kind !== 'ready') return
    const { result } = state
    function onMessage(event: MessageEvent) {
      const app = frame.current?.contentWindow
      if (!app || event.source !== app) return // only our own app's messages
      const message = event.data as RpcMessage
      if (message?.jsonrpc !== '2.0') return
      const send = (reply: object) => app.postMessage({ jsonrpc: '2.0', ...reply }, '*') // opaque origin: '*'
      switch (message.method) {
        case 'ui/initialize':
          send({
            id: message.id,
            result: {
              protocolVersion: PROTOCOL,
              hostInfo: { name: 'NOTARLY', version: '1.0.0' },
              hostCapabilities: {},
              hostContext: { theme: 'light', locale: i18n.language, displayMode: 'inline' },
            },
          })
          return
        case 'ui/notifications/initialized':
          send({ method: 'ui/notifications/tool-input', params: { arguments: JSON.parse(argsJson) as object } })
          send({ method: 'ui/notifications/tool-result', params: result })
          return
        case 'ui/notifications/size-changed':
          if (typeof message.params?.height === 'number') setHeight(Math.min(Math.max(message.params.height, 80), 900))
          return
        default:
          // This host offers the app nothing else (no tool calls, links or messages): say so, never hang it.
          if (message.id !== undefined) send({ id: message.id, error: { code: -32601, message: 'Not supported by this host' } })
      }
    }
    window.addEventListener('message', onMessage)
    return () => window.removeEventListener('message', onMessage)
  }, [state, argsJson, i18n.language])

  return (
    <div className="flex flex-col gap-1.5">
      <span className="w-fit rounded-full border border-sidebar-border px-2 py-0.5 text-[0.65rem] tracking-wide text-sidebar-foreground/70 uppercase">
        {t('mcpApp.tag')}
      </span>
      {state.kind === 'loading' && <Skeleton className="h-24 bg-sidebar-accent" aria-label={t('mcpApp.loading')} />}
      {state.kind === 'error' && (
        <p role="alert" className="text-xs break-words text-destructive">
          {t('mcpApp.error', { detail: state.text })}
        </p>
      )}
      {state.kind === 'ready' && (
        <iframe
          ref={frame}
          title={t('mcpApp.title', { tool })}
          srcDoc={state.html}
          sandbox="allow-scripts"
          style={{ height }}
          className="w-full rounded-lg border border-sidebar-border bg-white"
        />
      )}
    </div>
  )
}
