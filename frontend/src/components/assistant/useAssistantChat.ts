import { useCallback, useEffect, useState } from 'react'

import {
  decideAssistantStep,
  getAssistantChat,
  sendAssistantMessage,
  type AssistantConversation,
} from '@/lib/api'

// The client's conversation with their assistant. Every call returns the whole conversation as agent 2 keeps it,
// so what is shown is always what the assistant has, never a guess (rule 6).
export function useAssistantChat(chatId: string | null) {
  const [chat, setChat] = useState<AssistantConversation | null>(null)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  // The client's message while the assistant works on it.
  const [sending, setSending] = useState<string | null>(null)

  const run = useCallback(async (call: () => Promise<AssistantConversation>) => {
    setBusy(true)
    setError(null)
    try {
      setChat(await call())
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err))
    } finally {
      setBusy(false)
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    let active = true
    getAssistantChat(chatId)
      .then((found) => active && setChat(found))
      .catch((err: unknown) => active && setError(err instanceof Error ? err.message : String(err)))
      .finally(() => active && setLoading(false))
    return () => {
      active = false
    }
  }, [chatId])

  async function send(text: string) {
    setSending(text)
    await run(() => sendAssistantMessage(text, chatId))
    setSending(null)
  }

  // After a failed turn the conversation may still have changed (the client's message is kept): show what it is
  // now, and keep the error.
  useEffect(() => {
    if (!error) return
    let active = true
    getAssistantChat(chatId)
      .then((found) => active && setChat(found))
      .catch(() => {}) // the error already shown says why
    return () => {
      active = false
    }
  }, [error, chatId])

  async function decide(confirmed: boolean) {
    const pending = chat?.pending
    if (pending) await run(() => decideAssistantStep(pending, confirmed, chatId))
  }

  return { chat, loading, busy, error, sending, send, decide, reload: () => run(() => getAssistantChat(chatId)) }
}
