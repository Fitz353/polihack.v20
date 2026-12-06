import { fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import OfficeChatPanel from '@/components/chat/OfficeChatPanel'
import type { PendingApproval } from '@/lib/api'

// The real @ag-ui/client against a mocked fetch: the event streams below are what /api/agent sent for the same
// conversation on the fake model (backend/tests/test_office_agent.py).
const THREAD = 'thread-1'
const REQUEST_ARGS = {
  case_id: 2,
  party: 'seller',
  kind: 'document',
  doc_type: 'id_card',
  message: 'Please upload a clearer photo of your ID card.',
}
const APPROVAL: PendingApproval = { call_id: 'confirm-1', tool: 'create_request', args: REQUEST_ARGS }

const run = (id: string, events: object[]) => [
  { type: 'RUN_STARTED', threadId: THREAD, runId: id },
  ...events,
  { type: 'RUN_FINISHED', threadId: THREAD, runId: id },
]
const reply = (id: string, text: string) => [
  { type: 'TEXT_MESSAGE_START', messageId: id, role: 'assistant' },
  { type: 'TEXT_MESSAGE_CONTENT', messageId: id, delta: text },
  { type: 'TEXT_MESSAGE_END', messageId: id },
]
const CHECKS_RUN = run('r1', [
  { type: 'TOOL_CALL_START', toolCallId: 'call-1', toolCallName: 'run_checks' },
  { type: 'TOOL_CALL_ARGS', toolCallId: 'call-1', delta: '{"case_id":2}' },
  { type: 'TOOL_CALL_END', toolCallId: 'call-1' },
  { type: 'TOOL_CALL_RESULT', messageId: 'm1', toolCallId: 'call-1', content: '{"checks":{}}' },
  ...reply('a1', 'Case 2 is blocked by the fiscal certificate.'),
])
const PAUSED_RUN = [
  { type: 'RUN_STARTED', threadId: THREAD, runId: 'r2' },
  { type: 'TOOL_CALL_START', toolCallId: 'call-2', toolCallName: 'create_request' },
  { type: 'TOOL_CALL_ARGS', toolCallId: 'call-2', delta: JSON.stringify(REQUEST_ARGS) },
  { type: 'TOOL_CALL_END', toolCallId: 'call-2' },
  { type: 'TOOL_CALL_START', toolCallId: 'confirm-1', toolCallName: 'adk_request_confirmation' },
  {
    type: 'TOOL_CALL_ARGS',
    toolCallId: 'confirm-1',
    delta: JSON.stringify({ originalFunctionCall: { id: 'call-2', args: REQUEST_ARGS, name: 'create_request' } }),
  },
  {
    type: 'TOOL_CALL_RESULT',
    messageId: 'm2',
    toolCallId: 'call-2',
    content: '{"error": "This tool call requires confirmation, please approve or reject."}',
  },
  { type: 'TOOL_CALL_END', toolCallId: 'confirm-1' },
  {
    type: 'RUN_FINISHED',
    threadId: THREAD,
    runId: 'r2',
    outcome: { type: 'interrupt', interrupts: [{ id: 'confirm-1', reason: 'confirmation' }] },
  },
]
const APPROVED_RUN = run('r3', [
  { type: 'TOOL_CALL_RESULT', messageId: 'm3', toolCallId: 'call-2', content: '{"request_id": 19, "status": "open"}' },
  ...reply('a3', 'I sent the request to the seller.'),
])

type Route = { runs: object[][]; approvals: PendingApproval[][]; history?: object[]; agentStatus?: number }
let route: Route
const agentBodies: { resume?: unknown; messages: unknown[] }[] = []

function sse(events: object[]): Response {
  const body = events.map((event) => `data: ${JSON.stringify(event)}\n\n`).join('')
  return new Response(body, { headers: { 'Content-Type': 'text/event-stream' } })
}

beforeEach(() => {
  localStorage.setItem('notarly.officeThread.1', THREAD)
  agentBodies.length = 0
  route = { runs: [], approvals: [] }
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input)
      if (url.startsWith('/api/agents/state')) return Response.json({ messages: route.history ?? [] })
      if (url.startsWith('/api/agent/approvals')) return Response.json(route.approvals.shift() ?? [])
      if (url === '/api/agent') {
        agentBodies.push(JSON.parse(String(init?.body)))
        if (route.agentStatus) return new Response('{"detail":"Only the notary chats with the office agent"}', { status: route.agentStatus })
        return sse(route.runs.shift() ?? [])
      }
      throw new Error(`unexpected fetch ${url}`)
    }),
  )
})

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
})

function renderPanel() {
  render(<OfficeChatPanel userId={1} onClose={() => {}} />)
}

// The reply also goes to a screen-reader announcement, so look in the conversation itself.
async function inThread(text: string) {
  return within(await screen.findByRole('log')).findByText(text)
}

async function ask(text: string) {
  const input = await screen.findByLabelText('Message to the office agent')
  fireEvent.change(input, { target: { value: text } })
  fireEvent.click(screen.getByRole('button', { name: 'Send' }))
}

describe('office agent chat', () => {
  it('offers starting questions, then shows the reply and the tools the agent used', async () => {
    route.runs = [CHECKS_RUN]
    renderPanel()
    fireEvent.click(await screen.findByRole('button', { name: 'Run the checks on case 2' }))
    expect(screen.getByLabelText('Message to the office agent')).toHaveValue('Run the checks on case 2')
    fireEvent.click(screen.getByRole('button', { name: 'Send' }))
    expect(await inThread('Case 2 is blocked by the fiscal certificate.')).toBeInTheDocument()
    expect(screen.getByText('Run the checks on case 2')).toBeInTheDocument()
    expect(screen.getByText('Ran the checks')).toBeInTheDocument()
    expect(agentBodies[0].messages).toHaveLength(1)
  })

  it('shows the request the agent wants to send, and sends it only when the notary approves', async () => {
    route.runs = [PAUSED_RUN, APPROVED_RUN]
    route.approvals = [[], [APPROVAL], []] // on opening, after the first run, after the approval
    renderPanel()
    await ask('Ask the seller of case 2 for a clearer ID photo')

    const card = await screen.findByRole('region', { name: 'Approval needed' })
    expect(within(card).getByText('Send this request to the client?')).toBeInTheDocument()
    expect(within(card).getByText('Seller, case #2')).toBeInTheDocument()
    expect(within(card).getByText('ID card')).toBeInTheDocument()
    expect(within(card).getByText('Please upload a clearer photo of your ID card.')).toBeInTheDocument()
    expect(screen.getByText('waiting for your approval', { exact: false })).toBeInTheDocument()
    expect(screen.getByText('Approve or reject the request above first.')).toBeInTheDocument()

    fireEvent.click(within(card).getByRole('button', { name: 'Approve and send' }))
    expect(await inThread('I sent the request to the seller.')).toBeInTheDocument()
    expect(agentBodies[1].resume).toEqual([
      { interruptId: 'confirm-1', status: 'resolved', payload: { confirmed: true } },
    ])
    expect(screen.queryByRole('region', { name: 'Approval needed' })).not.toBeInTheDocument()
  })

  it('sends a rejection as not confirmed', async () => {
    route.runs = [PAUSED_RUN, run('r4', reply('a4', 'The request was not sent.'))]
    route.approvals = [[], [APPROVAL], []]
    renderPanel()
    await ask('Ask the seller of case 2 for a clearer ID photo')
    fireEvent.click(await screen.findByRole('button', { name: 'Reject' }))
    expect(await inThread('The request was not sent.')).toBeInTheDocument()
    expect(agentBodies[1].resume).toEqual([
      { interruptId: 'confirm-1', status: 'resolved', payload: { confirmed: false } },
    ])
  })

  it('brings back the conversation and an open approval after a refresh', async () => {
    route.history = [{ id: 'u1', role: 'user', content: 'Ask the seller of case 2 for a clearer ID photo' }]
    route.approvals = [[APPROVAL], []]
    route.runs = [APPROVED_RUN]
    renderPanel()
    expect(await screen.findByText('Ask the seller of case 2 for a clearer ID photo')).toBeInTheDocument()
    fireEvent.click(await screen.findByRole('button', { name: 'Approve and send' }))
    expect(await inThread('I sent the request to the seller.')).toBeInTheDocument()
    expect(agentBodies[0].resume).toEqual([
      { interruptId: 'confirm-1', status: 'resolved', payload: { confirmed: true } },
    ])
  })

  it('shows why a run failed', async () => {
    route.runs = [
      [
        { type: 'RUN_STARTED', threadId: THREAD, runId: 'r5' },
        { type: 'RUN_ERROR', message: 'No model key: set GOOGLE_API_KEY in .env to chat with the office agent' },
      ],
    ]
    renderPanel()
    await ask('Hello')
    expect(await screen.findByRole('alert')).toHaveTextContent('No model key: set GOOGLE_API_KEY')
  })

  it('never shows a tool without a result as done when the run fails', async () => {
    route.runs = [
      [
        { type: 'RUN_STARTED', threadId: THREAD, runId: 'r6' },
        { type: 'TOOL_CALL_START', toolCallId: 'call-6', toolCallName: 'run_checks' },
        { type: 'TOOL_CALL_ARGS', toolCallId: 'call-6', delta: '{"case_id":2}' },
        { type: 'TOOL_CALL_END', toolCallId: 'call-6' },
        { type: 'RUN_ERROR', message: '503 UNAVAILABLE' },
      ],
    ]
    renderPanel()
    await ask('Run the checks on case 2')
    expect(await screen.findByRole('alert')).toHaveTextContent('503 UNAVAILABLE')
    expect(screen.getByText('· no result: stopped or failed')).toBeInTheDocument()
  })

  it('shows a refused run as an error', async () => {
    route.agentStatus = 403
    renderPanel()
    await ask('Hello')
    expect(await screen.findByRole('alert')).toHaveTextContent('The agent run failed')
  })
})
