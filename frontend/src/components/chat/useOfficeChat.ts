import { useEffect, useMemo, useState } from 'react'
import type { Message, ResumeEntry } from '@ag-ui/client'

import { getAgentApprovals, getAgentThread, type PendingApproval } from '@/lib/api'
import { createOfficeAgent, setOpenInterrupts } from '@/lib/officeAgent'

const message = (err: unknown) => (err instanceof Error ? err.message : String(err))

export type OfficeChat = {
  messages: Message[]
  approvals: PendingApproval[]
  // Decisions taken on approvals while others are still open (all go to the agent in one run).
  decisions: Record<string, boolean>
  running: boolean
  loading: boolean
  error: string | null
  send: (text: string) => Promise<void>
  decide: (callId: string, confirmed: boolean) => Promise<void>
  stop: () => void
}

// One AG-UI thread with the office agent. Mount it keyed by the thread id: a new thread starts from scratch.
export function useOfficeChat(threadId: string): OfficeChat {
  const agent = useMemo(() => createOfficeAgent(threadId), [threadId])
  const [messages, setMessages] = useState<Message[]>([])
  const [approvals, setApprovals] = useState<PendingApproval[]>([])
  const [running, setRunning] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [decisions, setDecisions] = useState<Record<string, boolean>>({})

  // What the server still waits on, as cards and as the client's own open interrupts.
  async function refreshApprovals() {
    const open = await getAgentApprovals(threadId)
    setOpenInterrupts(agent, open)
    setApprovals(open)
    setDecisions({})
  }

  useEffect(() => {
    const { unsubscribe } = agent.subscribe({
      onMessagesChanged: ({ messages: next }) => setMessages([...next]),
      onRunErrorEvent: ({ event }) => setError(event.message),
    })
    Promise.all([getAgentThread(threadId), getAgentApprovals(threadId)]).then(
      ([history, open]) => {
        agent.setMessages(history)
        setOpenInterrupts(agent, open)
        setMessages(history)
        setApprovals(open)
        setLoading(false)
      },
      (err: unknown) => {
        setError(message(err))
        setLoading(false)
      },
    )
    return () => {
      unsubscribe()
      agent.abortRun()
    }
  }, [agent, threadId])

  async function run(resume?: ResumeEntry[]) {
    setRunning(true)
    setError(null)
    try {
      await agent.runAgent(resume ? { resume } : {})
    } catch (err) {
      setError(message(err))
    } finally {
      setRunning(false)
    }
    try {
      await refreshApprovals()
    } catch (err) {
      setError(message(err))
    }
  }

  return {
    messages,
    approvals,
    decisions,
    running,
    loading,
    error,
    async send(text) {
      agent.addMessage({ id: crypto.randomUUID(), role: 'user', content: text })
      setMessages([...agent.messages])
      await run()
    },
    // The agent needs every open approval answered in the same run: with several open, the run waits for the last.
    async decide(callId, confirmed) {
      const all = { ...decisions, [callId]: confirmed }
      if (approvals.some((approval) => !(approval.call_id in all))) {
        setDecisions(all)
        return
      }
      await run(
        approvals.map((approval) => ({
          interruptId: approval.call_id,
          status: 'resolved',
          payload: { confirmed: all[approval.call_id] },
        })),
      )
    },
    stop: () => agent.abortRun(),
  }
}
