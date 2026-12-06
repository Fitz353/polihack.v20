import { HttpAgent } from '@ag-ui/client'

import type { PendingApproval } from '@/lib/api'

// The notary's conversation with the office agent over AG-UI (docs/decisions.md 2026-12-05, spike): one thread per
// notary, kept in this browser; the backend keeps the thread itself (ADK sessions in Postgres).

export const AGENT_URL = '/api/agent'
// The tool ADK calls when a tool needs the user's approval; its card comes from GET /api/agent/approvals.
export const CONFIRMATION_TOOL = 'adk_request_confirmation'

const threadKey = (userId: number) => `notarly.officeThread.${userId}`

export function threadIdFor(userId: number): string {
  const stored = localStorage.getItem(threadKey(userId))
  if (stored) return stored
  return newThreadId(userId)
}

export function newThreadId(userId: number): string {
  const id = crypto.randomUUID()
  localStorage.setItem(threadKey(userId), id)
  return id
}

export function createOfficeAgent(threadId: string): HttpAgent {
  return new HttpAgent({ url: AGENT_URL, threadId })
}

// The client refuses a run that leaves an open interrupt unanswered; after a refresh it only knows them from here.
export function setOpenInterrupts(agent: HttpAgent, approvals: PendingApproval[]): void {
  agent.pendingInterrupts = approvals.map((approval) => ({ id: approval.call_id, reason: 'confirmation' }))
}
