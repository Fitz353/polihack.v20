import { act, fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import * as api from '@/lib/api'
import { ApiError, type Booking, type Case, type CaseDocument, type ChecklistItem, type DocRequest, type User } from '@/lib/api'
import { SessionContext, type Session } from '@/lib/session'
import PortalCasePage from '@/pages/PortalCasePage'
import PortalPage from '@/pages/PortalPage'

// The client's endpoints, shaped like contracts/openapi.json; the backend scopes them to the signed-in client.
const SELLER: User = { id: 2, username: 'seller', display_name: 'Andrei Popa', role: 'seller' }
const CASE: Case = {
  id: 1,
  number: 'NTR-2026-001',
  status: 'open',
  appointment_at: '2026-12-07T08:00:00Z',
  parties: [
    { user_id: 2, display_name: 'Andrei Popa', party_role: 'seller' },
    { user_id: 3, display_name: 'Maria Dumitru', party_role: 'buyer' },
  ],
  reason: '',
  contract_type: 'apartment_sale',
  property_type: 'apartment',
  notary_id: 1,
  facts: { seller: { married: true } },
}
const BOOKING: Booking = {
  id: 4,
  party_role: 'seller',
  property_type: 'apartment',
  slot_start: '2026-12-09T08:00:00Z',
  answers: {},
  requested_by_id: 2,
  contract_type: 'apartment_sale',
  status: 'pending',
  case_id: null,
  created_at: '2026-12-05T10:00:00Z',
}
function item(overrides: Partial<ChecklistItem>): ChecklistItem {
  return {
    doc_type: 'id_card',
    from_party: 'seller',
    phase: 'must_have',
    validity_kind: 'none',
    validity_amount: null,
    status: 'missing',
    document_id: null,
    ...overrides,
  }
}
const CHECKLIST: ChecklistItem[] = [
  item({ doc_type: 'id_card', status: 'uploaded', document_id: 11 }),
  item({ doc_type: 'fiscal_certificate' }),
  item({ doc_type: 'id_card', from_party: 'seller_spouse' }),
  item({ doc_type: 'id_card', from_party: 'buyer' }),
]
const REQUEST: DocRequest = {
  id: 8,
  case_id: 1,
  to_user_id: 2,
  kind: 'document',
  doc_type: 'fiscal_certificate',
  message: 'Please upload the fiscal certificate.',
  due_at: null,
  created_by_actor: 'office_agent',
  status: 'open',
  answer_text: null,
  answer_document_id: null,
  answered_at: null,
  created_at: '2026-11-30T10:00:00Z',
}
const UPLOADED: CaseDocument = {
  id: 21,
  case_id: 1,
  doc_type: 'fiscal_certificate',
  party: 'seller',
  version: 1,
  is_current: true,
  filename: 'fiscal.pdf',
  mime_type: 'application/pdf',
  size_bytes: 10,
  uploaded_by_id: 2,
  created_at: '2026-12-06T10:00:00Z',
}

vi.mock('@/lib/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@/lib/api')>()),
  getCases: vi.fn(),
  getBookings: vi.fn(),
  getCase: vi.fn(),
  getChecklist: vi.fn(),
  getRequests: vi.fn(),
  uploadDocument: vi.fn(),
  answerRequest: vi.fn(),
  setMyFacts: vi.fn(),
}))

const SESSION: Session = { status: 'signedIn', user: SELLER, signIn: vi.fn(), signOut: vi.fn() }

function renderAt(path: string) {
  render(
    <SessionContext.Provider value={SESSION}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/portal" element={<PortalPage />} />
          <Route path="/portal/cases/:caseId" element={<PortalCasePage />} />
        </Routes>
      </MemoryRouter>
    </SessionContext.Provider>,
  )
}

function card(title: string) {
  return screen.getByText(title).closest('[data-slot="card"]') as HTMLElement
}

beforeEach(() => {
  vi.mocked(api.getCases).mockResolvedValue([CASE])
  vi.mocked(api.getBookings).mockResolvedValue([BOOKING])
  vi.mocked(api.getCase).mockResolvedValue(CASE)
  vi.mocked(api.getChecklist).mockResolvedValue(CHECKLIST)
  vi.mocked(api.getRequests).mockResolvedValue([REQUEST])
})

afterEach(() => {
  vi.useRealTimers()
})

describe('client portal', () => {
  it('lists the client cases and booking requests', async () => {
    renderAt('/portal')
    expect(await screen.findByText('Hello, Andrei Popa')).toBeInTheDocument()
    expect(await screen.findByRole('link', { name: /NTR-2026-001/ })).toHaveAttribute('href', '/portal/cases/1')
    const bookings = card('Your booking requests')
    expect(await within(bookings).findByText('Waiting for the office')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Book an appointment' })).toHaveAttribute('href', '/portal/book')
  })

  it('says so when the client has no case and no booking yet', async () => {
    vi.mocked(api.getCases).mockResolvedValue([])
    vi.mocked(api.getBookings).mockResolvedValue([])
    renderAt('/portal')
    expect(await screen.findByText(/You don't have a case yet/)).toBeInTheDocument()
    expect(await screen.findByText('No booking requests yet.')).toBeInTheDocument()
  })

  it('shows the real error when the cases fail to load', async () => {
    vi.mocked(api.getCases).mockRejectedValue(new ApiError(500, 'Database down'))
    renderAt('/portal')
    expect(await screen.findByText('Database down')).toBeInTheDocument()
  })

  it("lists only the client's side of the checklist, what is still needed first", async () => {
    renderAt('/portal/cases/1')
    await screen.findByText('What we still need from you')
    const needed = card('What we still need from you')
    expect(await within(needed).findByText('2 documents still needed')).toBeInTheDocument()
    const rows = within(needed).getAllByRole('listitem')
    expect(rows).toHaveLength(3) // the buyer's ID card is not the seller's to send
    expect(rows[0]).toHaveTextContent('Fiscal certificate')
    expect(rows[1]).toHaveTextContent("Seller's spouse")
    expect(within(rows[2]).getByRole('link', { name: /Open/ })).toHaveAttribute('href', api.documentFileUrl(11))
  })

  it('uploads a missing document in place and reloads the checklist', async () => {
    vi.mocked(api.uploadDocument).mockResolvedValue(UPLOADED)
    renderAt('/portal/cases/1')
    const input = await screen.findByLabelText('Upload Fiscal certificate', { selector: 'input' })
    const file = new File(['%PDF'], 'fiscal.pdf', { type: 'application/pdf' })
    fireEvent.change(input, { target: { files: [file] } })
    await vi.waitFor(() => expect(api.uploadDocument).toHaveBeenCalledWith(1, 'fiscal_certificate', 'seller', file))
    await vi.waitFor(() => expect(api.getChecklist).toHaveBeenCalledTimes(2))
  })

  it('shows why an upload failed', async () => {
    vi.mocked(api.uploadDocument).mockRejectedValue(new ApiError(413, 'File too large'))
    renderAt('/portal/cases/1')
    const input = await screen.findByLabelText('Upload Fiscal certificate', { selector: 'input' })
    fireEvent.change(input, { target: { files: [new File(['x'], 'big.pdf', { type: 'application/pdf' })] } })
    expect(await screen.findByText(/File too large/)).toBeInTheDocument()
  })

  it('answers an office request with a text', async () => {
    vi.mocked(api.answerRequest).mockResolvedValue({ ...REQUEST, status: 'answered', answer_text: 'Tomorrow' })
    renderAt('/portal/cases/1')
    expect(await screen.findByText('Please upload the fiscal certificate.')).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('Your reply'), { target: { value: ' Tomorrow ' } })
    fireEvent.click(screen.getByRole('button', { name: 'Send reply' }))
    await vi.waitFor(() =>
      expect(api.answerRequest).toHaveBeenCalledWith(8, { answer_text: 'Tomorrow', answer_document_id: null }),
    )
    await vi.waitFor(() => expect(api.getRequests).toHaveBeenCalledTimes(2))
  })

  it('answers a document request by uploading the document', async () => {
    vi.mocked(api.uploadDocument).mockResolvedValue(UPLOADED)
    vi.mocked(api.answerRequest).mockResolvedValue({ ...REQUEST, status: 'answered', answer_document_id: 21 })
    renderAt('/portal/cases/1')
    const input = await screen.findByLabelText('Send Fiscal certificate')
    fireEvent.change(input, { target: { files: [new File(['%PDF'], 'fiscal.pdf', { type: 'application/pdf' })] } })
    await vi.waitFor(() =>
      expect(api.answerRequest).toHaveBeenCalledWith(8, { answer_text: null, answer_document_id: 21 }),
    )
  })

  it('shows why an answer failed', async () => {
    vi.mocked(api.answerRequest).mockRejectedValue(new ApiError(409, 'Request already answered'))
    renderAt('/portal/cases/1')
    fireEvent.change(await screen.findByLabelText('Your reply'), { target: { value: 'Tomorrow' } })
    fireEvent.click(screen.getByRole('button', { name: 'Send reply' }))
    expect(await screen.findByText("Couldn't send your answer: Request already answered")).toBeInTheDocument()
  })

  it('after an upload whose answer failed, says the file is in and retries without uploading again', async () => {
    vi.mocked(api.uploadDocument).mockResolvedValue(UPLOADED)
    vi.mocked(api.answerRequest)
      .mockRejectedValueOnce(new ApiError(500, 'Server error'))
      .mockResolvedValue({ ...REQUEST, status: 'answered', answer_document_id: 21 })
    renderAt('/portal/cases/1')
    const input = await screen.findByLabelText('Send Fiscal certificate')
    fireEvent.change(input, { target: { files: [new File(['%PDF'], 'fiscal.pdf', { type: 'application/pdf' })] } })
    expect(
      await screen.findByText("Your document was uploaded, but the answer wasn't sent: Server error"),
    ).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Try again' }))
    await vi.waitFor(() => expect(api.answerRequest).toHaveBeenCalledTimes(2))
    expect(api.answerRequest).toHaveBeenLastCalledWith(8, { answer_text: null, answer_document_id: 21 })
    expect(api.uploadDocument).toHaveBeenCalledTimes(1)
  })

  it('says so when a case refresh fails, keeping the case on screen', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    vi.mocked(api.getCase).mockResolvedValueOnce(CASE).mockRejectedValue(new Error('Network down'))
    renderAt('/portal/cases/1')
    expect(await screen.findByText('NTR-2026-001')).toBeInTheDocument()
    await act(() => vi.advanceTimersByTimeAsync(30_000))
    expect(await screen.findByText("Couldn't refresh: Network down. Showing the last data.")).toBeInTheDocument()
    expect(screen.getByText('NTR-2026-001')).toBeInTheDocument()
  })

  it('shows an answered request with its answer and no reply box', async () => {
    vi.mocked(api.getRequests).mockResolvedValue([{ ...REQUEST, status: 'answered', answer_text: 'Sent it by post' }])
    renderAt('/portal/cases/1')
    expect(await screen.findByText('Sent it by post')).toBeInTheDocument()
    expect(screen.queryByLabelText('Your reply')).not.toBeInTheDocument()
  })

  it('saves an answer about the client and reloads the case and checklist', async () => {
    vi.mocked(api.setMyFacts).mockResolvedValue(CASE)
    renderAt('/portal/cases/1')
    const married = await screen.findByRole('group', { name: 'Are you married?' })
    expect(within(married).getByRole('button', { name: 'Yes' })).toHaveAttribute('aria-pressed', 'true')
    const mortgage = screen.getByRole('group', { name: 'Is there a mortgage on the property?' })
    fireEvent.click(within(mortgage).getByRole('button', { name: 'No' }))
    await vi.waitFor(() => expect(api.setMyFacts).toHaveBeenCalledWith(1, { mortgage: false }))
    await vi.waitFor(() => expect(api.getChecklist).toHaveBeenCalledTimes(2))
    expect(api.getCase).toHaveBeenCalledTimes(2)
  })

  it('shows why saving an answer failed', async () => {
    vi.mocked(api.setMyFacts).mockRejectedValue(new ApiError(403, 'Not a party to this case'))
    renderAt('/portal/cases/1')
    const divorced = await screen.findByRole('group', { name: 'Have you been divorced?' })
    fireEvent.click(within(divorced).getByRole('button', { name: 'Yes' }))
    expect(await screen.findByText("Couldn't save your answer: Not a party to this case")).toBeInTheDocument()
  })
})
