import { StrictMode } from 'react'
import { fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import AssistantChatPanel from '@/components/assistant/AssistantChatPanel'
import type { AssistantChatMessage, AssistantConversation } from '@/lib/api'

// The conversations below are what GET/POST /api/my-assistant/* return for agent 2's tasks
// (backend/tests/test_client_chat.py): the office's request, a tool that showed upload cards, a paused answer.
const CATALOG = 'https://notarly.local/a2ui/catalog/v1.json'
const line = (id: string, role: AssistantChatMessage['role'], text: string): AssistantChatMessage => ({
  id,
  role,
  text,
  tool: null,
  a2ui: null,
})
const UPLOAD_CARDS: AssistantChatMessage = {
  id: 'a1:0',
  role: 'assistant',
  text: null,
  tool: { name: 'show_my_requests', status: 'done', error: null },
  a2ui: [
    { version: '1.0', createSurface: { surfaceId: 'call-1', catalogId: CATALOG } },
    {
      version: '1.0',
      updateComponents: {
        surfaceId: 'call-1',
        components: [
          { id: 'root', component: 'Stack', children: ['request_9'] },
          {
            id: 'request_9',
            component: 'UploadRequest',
            document: 'id_card',
            reason: 'The photo is unreadable.',
            onUpload: { event: { name: 'upload', context: { request_id: 9, case_id: 14, doc_type: 'id_card' } } },
          },
        ],
      },
    },
  ],
}
const HISTORY: AssistantConversation = {
  messages: [line('o1:0', 'office', 'The ID photo is unreadable'), line('o2:0', 'assistant', 'Noted request 9.')],
  pending: null,
}
const SHOWN: AssistantConversation = {
  messages: [...HISTORY.messages, line('u1:0', 'client', 'What must I upload?'), UPLOAD_CARDS],
  pending: null,
}
const PAUSED: AssistantConversation = {
  messages: [
    line('u2:0', 'client', 'Tell them I am not married'),
    { id: 'a4:0', role: 'assistant', text: null, tool: { name: 'answer_request', status: 'waiting', error: null }, a2ui: null },
  ],
  pending: { task_id: 't2', call_id: 'confirm-1', tool: 'answer_request', args: { request_id: 7, answer_text: 'Not married' } },
}

const SLOT = '2026-12-07T09:00:00+02:00'
const SLOTS: AssistantConversation = {
  messages: [
    {
      id: 'a8:0',
      role: 'assistant',
      text: null,
      tool: { name: 'show_free_slots', status: 'done', error: null },
      a2ui: [
        { version: '1.0', createSurface: { surfaceId: 'call-8', catalogId: CATALOG } },
        {
          version: '1.0',
          updateComponents: {
            surfaceId: 'call-8',
            components: [
              {
                id: 'root',
                component: 'SlotPicker',
                slots: [SLOT],
                selected: { '@path': '/slot' },
                onPick: { event: { name: 'book', context: { slot: { '@path': '/slot' }, property_type: 'apartment' } } },
              },
            ],
          },
        },
        { version: '1.0', updateDataModel: { surfaceId: 'call-8', path: '/', value: { slot: '' } } },
      ],
    },
  ],
  pending: null,
}

type Call = { url: string; method: string; body: unknown }
let calls: Call[]
let answers: Record<string, () => Response>

beforeEach(() => {
  calls = []
  answers = {}
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input)
      const method = init?.method ?? 'GET'
      const body = typeof init?.body === 'string' ? JSON.parse(init.body) : init?.body
      calls.push({ url, method, body })
      const answer = answers[`${method} ${url}`]
      if (!answer) throw new Error(`unexpected fetch ${method} ${url}`)
      return answer()
    }),
  )
})

afterEach(() => {
  localStorage.clear()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

function renderPanel() {
  render(
    <StrictMode>
      <AssistantChatPanel userId={2} role="seller" onClose={() => {}} />
    </StrictMode>,
  )
}

async function inThread(text: string) {
  return within(await screen.findByRole('log')).findByText(text, { exact: false })
}

describe('the client chat with their assistant', () => {
  it('shows the office request in the conversation, then sends the client message', async () => {
    answers['GET /api/my-assistant/messages'] = () => Response.json(HISTORY)
    answers['POST /api/my-assistant/messages'] = () => Response.json(SHOWN)
    renderPanel()
    expect(await inThread('From the office: The ID photo is unreadable')).toBeInTheDocument()

    fireEvent.change(screen.getByLabelText('Message to Paperclip'), { target: { value: 'What must I upload?' } })
    fireEvent.click(screen.getByRole('button', { name: 'Send' }))

    expect(await screen.findByText('Showed what you need to upload')).toBeInTheDocument()
    expect(screen.getByText('Please upload: ID card')).toBeInTheDocument()
    expect(calls.at(-1)).toMatchObject({ method: 'POST', body: { text: 'What must I upload?' } })
  })

  it('uploads from a card as the client and answers the request, without the model', async () => {
    answers['GET /api/my-assistant/messages'] = () => Response.json(SHOWN)
    answers['POST /api/cases/14/documents'] = () => Response.json({ id: 31 })
    answers['POST /api/requests/9/answer'] = () => Response.json({ id: 9, status: 'answered' })
    const file = new File(['%PDF'], 'id.pdf', { type: 'application/pdf' })
    vi.spyOn(HTMLInputElement.prototype, 'click').mockImplementation(function (this: HTMLInputElement) {
      Object.defineProperty(this, 'files', { value: [file] })
      this.dispatchEvent(new Event('change'))
    })
    renderPanel()

    fireEvent.click(await screen.findByRole('button', { name: 'Upload' }))

    expect(await screen.findByText('Uploaded id.pdf and sent it to the office.')).toBeInTheDocument()
    const upload = calls.find((c) => c.url === '/api/cases/14/documents')?.body as FormData
    expect([upload.get('doc_type'), upload.get('party')]).toEqual(['id_card', 'seller'])
    expect(calls.find((c) => c.url === '/api/requests/9/answer')?.body).toEqual({
      answer_text: null,
      answer_document_id: 31,
    })
    expect(calls.filter((c) => c.url === '/api/my-assistant/messages' && c.method === 'POST')).toEqual([])
  })

  it('says so when the answer fails after the upload', async () => {
    answers['GET /api/my-assistant/messages'] = () => Response.json(SHOWN)
    answers['POST /api/cases/14/documents'] = () => Response.json({ id: 31 })
    answers['POST /api/requests/9/answer'] = () => Response.json({ detail: 'Request 9 is already answered' }, { status: 400 })
    vi.spyOn(HTMLInputElement.prototype, 'click').mockImplementation(function (this: HTMLInputElement) {
      Object.defineProperty(this, 'files', { value: [new File(['x'], 'id.pdf')] })
      this.dispatchEvent(new Event('change'))
    })
    renderPanel()
    fireEvent.click(await screen.findByRole('button', { name: 'Upload' }))
    expect(await screen.findByText(/uploaded, but the answer wasn't sent: Request 9 is already answered/)).toBeInTheDocument()
  })

  it.each([
    [true, 'Send it'],
    [false, "Don't send"],
  ])('sends the paused answer only on the client decision (%s)', async (confirmed, button) => {
    answers['GET /api/my-assistant/messages'] = () => Response.json(PAUSED)
    answers['POST /api/my-assistant/confirmations'] = () => Response.json({ messages: [], pending: null })
    renderPanel()

    const card = await screen.findByRole('region', { name: 'Your OK needed' })
    expect(within(card).getByText('Send this answer to the office?')).toBeInTheDocument()
    expect(within(card).getByText('Not married')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Send' })).toBeDisabled()

    fireEvent.click(within(card).getByRole('button', { name: button }))
    expect(await screen.findByText(/Ask Paperclip what the office still needs/)).toBeInTheDocument()
    expect(calls.at(-1)?.body).toEqual({ task_id: 't2', call_id: 'confirm-1', confirmed })
  })

  it('books the picked time as the client, without the model', async () => {
    answers['GET /api/my-assistant/messages'] = () => Response.json(SLOTS)
    answers['POST /api/bookings'] = () => Response.json({ id: 4, slot_start: SLOT, status: 'pending' }, { status: 201 })
    renderPanel()

    const book = await screen.findByRole('button', { name: 'Book this time' })
    expect(book).toBeDisabled()
    fireEvent.click(screen.getByRole('button', { pressed: false }))
    fireEvent.click(book)

    expect(await screen.findByText(/Booking requested for/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Book this time' })).toBeDisabled() // no second request
    expect(calls.find((c) => c.url === '/api/bookings')?.body).toEqual({
      party_role: 'seller',
      property_type: 'apartment',
      slot_start: SLOT,
      answers: {},
    })
  })

  it('shows the real error when the slot was taken', async () => {
    answers['GET /api/my-assistant/messages'] = () => Response.json(SLOTS)
    answers['POST /api/bookings'] = () => Response.json({ detail: "That slot isn't free" }, { status: 409 })
    renderPanel()
    fireEvent.click(await screen.findByRole('button', { pressed: false }))
    fireEvent.click(screen.getByRole('button', { name: 'Book this time' }))
    expect(await screen.findByText(/That slot isn't free/)).toBeInTheDocument()
  })

  it('starts a new chat, keeps it after a reload, and closes it back to the main chat', async () => {
    answers['GET /api/my-assistant/messages'] = () => Response.json(HISTORY)
    renderPanel()
    expect(await inThread('From the office: The ID photo is unreadable')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'New chat' }))
    const chat = JSON.parse(localStorage.getItem('notarly.paperclipChats.2') ?? '[]')[0].id as string
    answers[`GET /api/my-assistant/messages?chat=${chat}`] = () => Response.json({ messages: [], pending: null })
    answers[`POST /api/my-assistant/messages?chat=${chat}`] = () =>
      Response.json({ messages: [line('n1:0', 'client', 'Fresh start'), line('n2:0', 'assistant', 'Hello!')], pending: null })
    expect(await screen.findByText(/Ask Paperclip what the office still needs/)).toBeInTheDocument()

    fireEvent.change(screen.getByLabelText('Message to Paperclip'), { target: { value: 'Fresh start' } })
    fireEvent.click(screen.getByRole('button', { name: 'Send' }))
    expect(await inThread('Hello!')).toBeInTheDocument()
    expect(localStorage.getItem('notarly.paperclipChat.2')).toBe(chat)

    fireEvent.pointerDown(screen.getByRole('button', { name: 'Chats' }), { button: 0, ctrlKey: false })
    fireEvent.click(await screen.findByRole('button', { name: /^Close Chat of/ }))
    expect(await inThread('From the office: The ID photo is unreadable')).toBeInTheDocument()
    expect(localStorage.getItem('notarly.paperclipChats.2')).toBe('[]')
  })

  it('shows the real error when the assistant cannot be reached', async () => {
    answers['GET /api/my-assistant/messages'] = () =>
      Response.json({ detail: 'Your assistant could not be reached: ConnectError' }, { status: 502 })
    renderPanel()
    expect(await screen.findByRole('alert')).toHaveTextContent('Your assistant could not be reached: ConnectError')
  })
})
