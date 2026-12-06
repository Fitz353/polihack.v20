import { act, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import * as api from '@/lib/api'
import { ApiError, DraftBlockedError, type Case, type CheckResult, type DocRequest, type Draft, type LegalQuestion } from '@/lib/api'
import CaseWorkspacePage from '@/pages/CaseWorkspacePage'

// Findings, Requests and Draft on their endpoints, shaped like contracts/openapi.json.
const CASE: Case = {
  id: 1,
  number: 'NTR-2026-001',
  status: 'open',
  appointment_at: '2026-12-07T08:00:00Z',
  parties: [
    { user_id: 2, display_name: 'Andrei Popa', party_role: 'seller' },
    { user_id: 3, display_name: 'Maria Dumitru', party_role: 'buyer' },
  ],
  reason: 'Conflict: area',
  contract_type: 'apartment_sale',
  property_type: 'apartment',
  notary_id: 1,
  facts: {},
}

const AREA_CONFLICT: CheckResult = {
  check_key: 'area_match',
  status: 'conflict',
  details: {
    field: 'property.area_m2',
    values: { 'seller.property_title': '68.20', 'office.land_registry_extract': '68.00' },
    missing: [],
    unreadable: [],
  },
  document_ids: [1, 2],
  updated_at: new Date().toISOString(),
}
const COMPLETENESS: CheckResult = {
  check_key: 'completeness',
  status: 'missing',
  details: { missing: [{ doc_type: 'fiscal_certificate', party: 'seller' }], unanswered: [] },
  document_ids: [],
  updated_at: new Date().toISOString(),
}
const QUESTION: LegalQuestion = {
  id: 5,
  case_id: 1,
  kind: 'spouse_consent',
  question: "Married: seller. Is the spouse's consent needed?",
  status: 'open',
  decision: null,
  decided_by_id: null,
  decided_at: null,
}
const REQUEST: DocRequest = {
  id: 8,
  case_id: 1,
  to_user_id: 2,
  kind: 'document',
  doc_type: 'fiscal_certificate',
  message: 'Please upload the fiscal certificate.',
  due_at: '2026-12-01T10:00:00Z',
  created_by_actor: 'office_agent',
  status: 'open',
  answer_text: null,
  answer_document_id: null,
  answered_at: null,
  created_at: '2026-11-30T10:00:00Z',
}
const DRAFT: Draft = {
  id: 3,
  case_id: 1,
  version: 1,
  status: 'generated',
  comment: null,
  approved_by_id: null,
  approved_at: null,
  created_at: new Date().toISOString(),
}

vi.mock('@/lib/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@/lib/api')>()),
  getCase: vi.fn(),
  getChecks: vi.fn(),
  runChecks: vi.fn(),
  getLegalQuestions: vi.fn(),
  decideLegalQuestion: vi.fn(),
  getRequests: vi.fn(),
  createRequest: vi.fn(),
  getCurrentDraft: vi.fn(),
  generateDraft: vi.fn(),
  approveDraft: vi.fn(),
  sendBackDraft: vi.fn(),
}))

function renderTab(tab: string) {
  render(
    <MemoryRouter initialEntries={[`/cases/1/${tab}`]}>
      <Routes>
        <Route path="/cases/:caseId/:tab?" element={<CaseWorkspacePage />} />
      </Routes>
    </MemoryRouter>,
  )
}

beforeEach(() => {
  vi.mocked(api.getCase).mockResolvedValue(CASE)
  vi.mocked(api.getChecks).mockResolvedValue([COMPLETENESS, AREA_CONFLICT])
  vi.mocked(api.getLegalQuestions).mockResolvedValue([QUESTION])
  vi.mocked(api.getRequests).mockResolvedValue([REQUEST])
  vi.mocked(api.getCurrentDraft).mockResolvedValue(null)
})

afterEach(() => {
  vi.useRealTimers()
})

describe('findings', () => {
  it('shows each check with its status and what it compared', async () => {
    renderTab('findings')
    expect(await screen.findByText('Area matches')).toBeInTheDocument()
    expect(screen.getByText('Conflict')).toBeInTheDocument()
    expect(
      screen.getByText('Read: Property title (Seller): 68.20 · Land registry extract (Office): 68.00'),
    ).toBeInTheDocument()
    expect(screen.getByText('Missing: Fiscal certificate (Seller)')).toBeInTheDocument()
  })

  it('names parties and dates in the check details, not raw keys', async () => {
    vi.mocked(api.getChecks).mockResolvedValue([
      { ...COMPLETENESS, check_key: 'marriage', status: 'missing', details: { married: [], unanswered: ['seller', 'buyer'] } },
      {
        ...COMPLETENESS,
        check_key: 'expiry',
        status: 'conflict',
        details: { expired: [{ document: 'seller.fiscal_certificate', valid_until: '2026-11-30' }], missing: [] },
      },
    ])
    renderTab('findings')
    expect(await screen.findByText('Waiting for an answer: Seller, Buyer')).toBeInTheDocument()
    expect(screen.getByText('Expired: Fiscal certificate (Seller), valid until Nov 30, 2026')).toBeInTheDocument()
  })

  it('runs the checks again', async () => {
    vi.mocked(api.runChecks).mockResolvedValue([])
    renderTab('findings')
    fireEvent.click(await screen.findByRole('button', { name: 'Run the checks' }))
    expect(api.runChecks).toHaveBeenCalledWith(1)
    await vi.waitFor(() => expect(api.getChecks).toHaveBeenCalledTimes(2))
  })

  it('decides a legal question with the notary text', async () => {
    vi.mocked(api.decideLegalQuestion).mockResolvedValue({ ...QUESTION, status: 'decided', decision: 'Consent needed' })
    renderTab('findings')
    fireEvent.change(await screen.findByLabelText('Your decision'), { target: { value: 'Consent needed' } })
    fireEvent.click(screen.getByRole('button', { name: 'Decide' }))
    expect(api.decideLegalQuestion).toHaveBeenCalledWith(5, 'Consent needed')
  })

  it('does not send an empty decision', async () => {
    renderTab('findings')
    fireEvent.click(await screen.findByRole('button', { name: 'Decide' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Write your decision first.')
    expect(api.decideLegalQuestion).not.toHaveBeenCalled()
  })
})

describe('requests', () => {
  it('lists requests with whom they are for, who sent them and overdue', async () => {
    renderTab('requests')
    expect(await screen.findByText('Please upload the fiscal certificate.')).toBeInTheDocument()
    expect(screen.getByText('To Andrei Popa')).toBeInTheDocument()
    expect(screen.getByText('Office agent')).toBeInTheDocument()
    expect(screen.getByText('Overdue')).toBeInTheDocument()
  })

  it('sends a new document request to a party', async () => {
    vi.mocked(api.createRequest).mockResolvedValue(REQUEST)
    renderTab('requests')
    await screen.findByText('Please upload the fiscal certificate.')
    fireEvent.change(screen.getByLabelText('To'), { target: { value: '3' } })
    fireEvent.change(screen.getByLabelText('Document'), { target: { value: 'id_card' } })
    fireEvent.change(screen.getByLabelText('Message'), { target: { value: 'Your ID card, please.' } })
    fireEvent.click(screen.getByRole('button', { name: 'Send request' }))
    expect(await screen.findByText('Request sent.')).toBeInTheDocument()
    expect(api.createRequest).toHaveBeenCalledWith(1, {
      to_user_id: 3,
      kind: 'document',
      doc_type: 'id_card',
      message: 'Your ID card, please.',
      due_at: null,
    })
  })

  it('shows why a request failed', async () => {
    vi.mocked(api.createRequest).mockRejectedValue(new ApiError(403, 'Not your case'))
    renderTab('requests')
    await screen.findByText('Please upload the fiscal certificate.')
    fireEvent.change(screen.getByLabelText('Message'), { target: { value: 'Hello' } })
    fireEvent.click(screen.getByRole('button', { name: 'Send request' }))
    expect(await screen.findByRole('alert')).toHaveTextContent("Couldn't send the request: Not your case")
  })
})

describe('draft', () => {
  it('lists what is missing when the draft cannot be generated', async () => {
    vi.mocked(api.generateDraft).mockRejectedValue(
      new DraftBlockedError({ unconfirmed_fields: ['property.area_m2'], missing_placeholders: [], open_legal_questions: [5] }),
    )
    renderTab('draft')
    fireEvent.click(await screen.findByRole('button', { name: 'Generate draft' }))
    const blocked = await screen.findByRole('alert')
    expect(blocked).toHaveTextContent('Values not confirmed: Area (m²).')
    expect(blocked).toHaveTextContent('1 legal question is still open.')
  })

  it('keeps Generate available when a refresh fails and there is no draft yet', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    vi.mocked(api.getCurrentDraft).mockResolvedValueOnce(null).mockRejectedValue(new ApiError(502, 'Bad gateway'))
    renderTab('draft')
    expect(await screen.findByText('No draft yet.')).toBeInTheDocument()
    await act(() => vi.advanceTimersByTimeAsync(15_000))
    expect(screen.getByRole('button', { name: 'Generate draft' })).toBeInTheDocument()
    expect(screen.getByRole('alert')).toHaveTextContent("Couldn't refresh: Bad gateway")
  })

  it('shows a generated draft, its Word file, and approves it', async () => {
    vi.mocked(api.getCurrentDraft).mockResolvedValue(DRAFT)
    vi.mocked(api.approveDraft).mockResolvedValue({ ...DRAFT, status: 'approved' })
    renderTab('draft')
    expect(await screen.findByText('Waiting for your approval')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Download Word' })).toHaveAttribute('href', '/api/drafts/3/file')
    fireEvent.click(screen.getByRole('button', { name: 'Approve' }))
    expect(api.approveDraft).toHaveBeenCalledWith(3)
  })

  it('sends a draft back only with a comment', async () => {
    vi.mocked(api.getCurrentDraft).mockResolvedValue(DRAFT)
    vi.mocked(api.sendBackDraft).mockResolvedValue({ ...DRAFT, status: 'sent_back', comment: 'Fix the area' })
    renderTab('draft')
    fireEvent.click(await screen.findByRole('button', { name: 'Send back' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Say what to change before sending it back.')
    fireEvent.change(screen.getByLabelText('Comment (needed to send it back)'), { target: { value: 'Fix the area' } })
    fireEvent.click(screen.getByRole('button', { name: 'Send back' }))
    expect(api.sendBackDraft).toHaveBeenCalledWith(3, 'Fix the area')
  })
})
