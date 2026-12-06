import { StrictMode } from 'react'
import { fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import OfficeChatPanel from '@/components/chat/OfficeChatPanel'

// A tool that shows something returns {"summary", "a2ui"} (docs/decisions.md, the transport rule): the chat renders
// the surface under the tool's line, and the notary's clicks go to the REST endpoints, not to the model.
const THREAD = 'thread-1'
const CATALOG = 'https://notarly.local/a2ui/catalog/v1.json'
const event = (name: string, context: object) => ({ event: { name, context } })
const surface = (id: string, components: object[]) => [
  { version: '1.0', createSurface: { surfaceId: id, catalogId: CATALOG } },
  { version: '1.0', updateComponents: { surfaceId: id, components } },
  { version: '1.0', updateDataModel: { surfaceId: id, path: '/', value: {} } },
]
const CONFLICTS = {
  summary: 'Shown 1 conflicts side by side: property.area_m2.',
  a2ui: surface('call-1', [
    { id: 'root', component: 'Stack', children: ['conflict_7'] },
    {
      id: 'conflict_7',
      component: 'ConflictComparison',
      label: 'property.area_m2',
      left: { document: 'property_title', documentId: 4, page: 2, quote: 'Suprafața utilă: 68,20 mp', value: '68.20' },
      right: { document: 'land_registry_extract', documentId: 5, page: 1, value: '74,50 mp' },
      onPickLeft: event('pick_value', { field_id: 7, value: '68.20' }),
      onPickRight: event('pick_value', { field_id: 7, value: '74,50 mp' }),
      onRequestDocument: event('request_document', { ref: 'land_registry_extract' }),
    },
  ]),
}
const FORM = {
  summary: 'Shown: 3 clean fields to confirm at once, 0 to review (none).',
  a2ui: surface('call-1', [
    { id: 'root', component: 'Stack', children: ['clean'] },
    { id: 'clean', component: 'ConfirmCleanFields', count: 3, onConfirmAll: event('confirm_clean_fields', { case_id: 2 }) },
  ]),
}

function showRun(tool: string, result: object) {
  return [
    { type: 'RUN_STARTED', threadId: THREAD, runId: 'r1' },
    { type: 'TOOL_CALL_START', toolCallId: 'call-1', toolCallName: tool },
    { type: 'TOOL_CALL_ARGS', toolCallId: 'call-1', delta: '{"case_id":2}' },
    { type: 'TOOL_CALL_END', toolCallId: 'call-1' },
    { type: 'TOOL_CALL_RESULT', messageId: 'm1', toolCallId: 'call-1', content: JSON.stringify(result) },
    { type: 'RUN_FINISHED', threadId: THREAD, runId: 'r1' },
  ]
}

let runs: object[][]
let confirmResponse: Response
const calls: { url: string; body?: unknown }[] = []

function sse(events: object[]): Response {
  return new Response(events.map((e) => `data: ${JSON.stringify(e)}\n\n`).join(''), {
    headers: { 'Content-Type': 'text/event-stream' },
  })
}

beforeEach(() => {
  localStorage.setItem('notarly.officeThread.1', THREAD)
  calls.length = 0
  runs = []
  confirmResponse = Response.json({ id: 7, value: '68.20', status: 'confirmed' })
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input)
      calls.push({ url, body: init?.body ? JSON.parse(String(init.body)) : undefined })
      if (url.startsWith('/api/agents/state')) return Response.json({ messages: [] })
      if (url.startsWith('/api/agent/approvals')) return Response.json([])
      if (url === '/api/agent') return sse(runs.shift() ?? [])
      if (url === '/api/fields/7/confirm') return confirmResponse
      if (url === '/api/cases/2/fields/confirm-clean') return Response.json({ confirmed: 3 })
      throw new Error(`unexpected fetch ${url}`)
    }),
  )
})

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
})

// StrictMode as in main.tsx: development runs effect clean-ups once, and surfaces must survive it.
async function ask(text: string) {
  render(
    <StrictMode>
      <OfficeChatPanel userId={1} onClose={() => {}} />
    </StrictMode>,
  )
  fireEvent.change(await screen.findByLabelText('Message to the office agent'), { target: { value: text } })
  fireEvent.click(screen.getByRole('button', { name: 'Send' }))
}

describe('A2UI in the office chat', () => {
  it('shows the conflict side by side, in the reader’s words, with a link to each document', async () => {
    runs = [showRun('show_conflicts', CONFLICTS)]
    await ask('Show me the conflicts in case 2')
    expect(await screen.findByText('Area (m²)')).toBeInTheDocument()
    expect(screen.getByText('A2UI')).toBeInTheDocument()
    expect(screen.getByText('Showed the conflicts')).toBeInTheDocument()
    expect(screen.getByText(/Property title, page 2: “Suprafața utilă: 68,20 mp”/)).toBeInTheDocument()
    expect(screen.getAllByRole('link', { name: 'Open' }).map((a) => a.getAttribute('href'))).toEqual([
      '/api/documents/4/file',
      '/api/documents/5/file',
    ])
  })

  it('confirms the value the notary picks through the API, not the model', async () => {
    runs = [showRun('show_conflicts', CONFLICTS)]
    await ask('Show me the conflicts in case 2')
    fireEvent.click((await screen.findAllByRole('button', { name: 'Use this value' }))[0])
    expect(await screen.findByText('Confirmed: 68.20')).toBeInTheDocument()
    expect(calls.find((c) => c.url === '/api/fields/7/confirm')?.body).toEqual({ value: '68.20' })
    expect(calls.filter((c) => c.url === '/api/agent')).toHaveLength(1)
    // Regression: one pick locked the whole surface, so the next conflict on it couldn't be decided.
    for (const button of screen.getAllByRole('button', { name: 'Use this value' })) expect(button).toBeEnabled()
  })

  it('shows the real error when the pick is refused', async () => {
    confirmResponse = new Response('{"detail":"\'99\' was not read from any of this field\'s documents"}', { status: 400 })
    runs = [showRun('show_conflicts', CONFLICTS)]
    await ask('Show me the conflicts in case 2')
    fireEvent.click((await screen.findAllByRole('button', { name: 'Use this value' }))[1])
    expect(await screen.findByRole('alert')).toHaveTextContent("was not read from any of this field's documents")
  })

  it('asks the agent to request the document again, so its request waits for approval', async () => {
    runs = [showRun('show_conflicts', CONFLICTS), []]
    await ask('Show me the conflicts in case 2')
    fireEvent.click(await screen.findByRole('button', { name: 'Ask for the document again' }))
    expect(await screen.findByText('Asked the agent to request it: approve the request below.')).toBeInTheDocument()
    const log = screen.getByRole('log')
    expect(
      within(log).getByText("Ask the client for the Land registry extract again: the values don't match."),
    ).toBeInTheDocument()
  })

  it('shows a surface the app can’t render as an error, and the chat keeps working', async () => {
    const bad = { summary: 'x', a2ui: surface('call-1', [{ id: 'not-an-identifier', component: 'Stack', children: [] }]) }
    runs = [showRun('show_case_form', bad)]
    await ask('Show the case form for case 2')
    expect(await screen.findByRole('alert')).toHaveTextContent("The agent sent something the app can't show")
    expect(screen.getByLabelText('Message to the office agent')).toBeEnabled()
  })

  it('confirms every clean field from the case form surface', async () => {
    runs = [showRun('show_case_form', FORM)]
    await ask('Show the case form for case 2')
    fireEvent.click(await screen.findByRole('button', { name: 'Confirm all clean fields' }))
    expect(await screen.findByText('Confirmed 3 values.')).toBeInTheDocument()
    expect(calls.some((c) => c.url === '/api/cases/2/fields/confirm-clean')).toBe(true)
  })
})
