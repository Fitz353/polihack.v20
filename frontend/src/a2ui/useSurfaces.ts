import { useEffect, useRef, useState } from 'react'
import { MessageProcessor, type ActionPayload } from '@a2ui/web_core'
import type { Message } from '@ag-ui/client'

import { notarlyCatalog } from '@/a2ui/catalog'

// What an action on a surface ended in: shown under the surface, with the real error when it failed (rule 6).
export type SurfaceStatus = { kind: 'busy' } | { kind: 'done'; text: string } | { kind: 'error'; text: string }

// Handles one action; resolves with what to tell the user, throws with the real error.
export type ActionHandler = (action: ActionPayload) => Promise<string>

type A2uiMessage = Record<string, unknown>

// The A2UI messages a tool result carries ({"summary", "a2ui"}: docs/decisions.md, the transport rule).
export function a2uiOf(message: Message): A2uiMessage[] | null {
  if (message.role !== 'tool' || typeof message.content !== 'string') return null
  try {
    const parsed = JSON.parse(message.content) as { a2ui?: unknown }
    return Array.isArray(parsed.a2ui) && parsed.a2ui.length > 0 ? (parsed.a2ui as A2uiMessage[]) : null
  } catch {
    return null
  }
}

// One renderer per conversation. Each tool result's surface is fed once (its id is the tool call id), so it
// renders under the call that made it, also after a refresh (the result is in the thread history).
// The processor lives as long as the conversation's component and is never disposed by hand: React's StrictMode
// runs effect clean-ups once in development, and a disposed processor silently drops every surface after that.
export function useSurfaces(messages: Message[], onAction: ActionHandler) {
  const [status, setStatus] = useState<Record<string, SurfaceStatus>>({})
  // Clicks queue here; the effect below runs each one once with the current handler.
  const [clicked, setClicked] = useState<ActionPayload[]>([])
  const [processor] = useState(
    () =>
      new MessageProcessor([notarlyCatalog], (action) => {
        setStatus((all) => ({ ...all, [action.surfaceId]: { kind: 'busy' } }))
        setClicked((all) => [...all, action])
      }),
  )
  const handled = useRef(0)

  useEffect(() => {
    for (const action of clicked.slice(handled.current)) {
      onAction(action).then(
        (text) => setStatus((all) => ({ ...all, [action.surfaceId]: { kind: 'done', text } })),
        (err: unknown) => {
          const text = err instanceof Error ? err.message : String(err)
          setStatus((all) => ({ ...all, [action.surfaceId]: { kind: 'error', text } }))
        },
      )
    }
    handled.current = clicked.length
  }, [clicked, onAction])

  // Each tool call's surface, or why it couldn't be shown (a malformed surface never takes the chat down).
  const fed = useRef(new Map<string, string | null>())

  // A new surface is fed while rendering, before it is shown: it only adds to the renderer's own model, once per
  // tool call (the ref remembers which), so nothing else re-renders.
  function surface(toolCallId: string) {
    if (!fed.current.has(toolCallId)) {
      const result = messages.find((m) => m.role === 'tool' && m.toolCallId === toolCallId)
      const a2ui = result ? a2uiOf(result) : null
      if (!a2ui) return undefined
      try {
        processor.processMessages(a2ui as never)
        fed.current.set(toolCallId, null)
      } catch (err) {
        fed.current.set(toolCallId, err instanceof Error ? err.message : String(err))
      }
    }
    const error = fed.current.get(toolCallId)
    if (error) return { error }
    const model = processor.model.surfacesMap.get(toolCallId)
    return model ? { model } : undefined
  }

  return { surface, status }
}
