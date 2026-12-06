import { act, fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import * as api from '@/lib/api'
import { ApiError, type Case, type CaseDocument, type CaseField, type CaseSummary, type ChecklistItem } from '@/lib/api'
import CasesPage from '@/pages/CasesPage'
import CaseWorkspacePage from '@/pages/CaseWorkspacePage'

// The case workspace's endpoints, shaped like contracts/openapi.json.
const SUMMARY: CaseSummary = {
  id: 1,
  number: 'NTR-2026-001',
  status: 'open',
  appointment_at: '2026-12-07T08:00:00Z',
  parties: [
    { user_id: 2, display_name: 'Andrei Popa', party_role: 'seller' },
    { user_id: 3, display_name: 'Maria Dumitru', party_role: 'buyer' },
  ],
  reason: 'Waiting on seller',
}
const CASE: Case = { ...SUMMARY, contract_type: 'apartment_sale', property_type: 'apartment', notary_id: 1, facts: {} }

const CHECKLIST: ChecklistItem[] = [
  {
    doc_type: 'land_registry_extract',
    from_party: 'office',
    phase: 'must_have',
    validity_kind: 'working_days',
    validity_amount: 10,
    status: 'uploaded',
    document_id: 4,
  },
  {
    doc_type: 'fiscal_certificate',
    from_party: 'seller',
    phase: 'must_have',
    validity_kind: 'days',
    validity_amount: 30,
    status: 'missing',
    document_id: null,
  },
]

const DOCUMENT: CaseDocument = {
  id: 4,
  case_id: 1,
  doc_type: 'land_registry_extract',
  party: 'office',
  version: 2,
  is_current: true,
  filename: 'extras-cf.pdf',
  mime_type: 'application/pdf',
  size_bytes: 1000,
  uploaded_by_id: 1,
  created_at: new Date().toISOString(),
}

const AREA: CaseField = {
  id: 10,
  field_key: 'property.area_m2',
  value: '68.20',
  status: 'unconfirmed',
  clean: true,
  sources: [{ id: 1, document_id: 4, field_key: 'property.area_m2', value: '68.20', page: 1, quote: 'Suprafața utilă: 68,20 mp' }],
  confirmed_by_id: null,
  confirmed_at: null,
}
const NAME: CaseField = { ...AREA, id: 11, field_key: 'seller.full_name', value: 'Andrei Popa', clean: false, status: 'out_of_date', sources: [] }

vi.mock('@/lib/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@/lib/api')>()),
  getCases: vi.fn(),
  getCase: vi.fn(),
  getChecklist: vi.fn(),
  getDocuments: vi.fn(),
  getDocumentFields: vi.fn(),
  uploadDocument: vi.fn(),
  getCaseFields: vi.fn(),
  confirmField: vi.fn(),
  confirmCleanFields: vi.fn(),
}))

function Where() {
  return <p data-testid="where">{useLocation().pathname}</p>
}

function renderAt(path: string) {
  render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/cases" element={<CasesPage />} />
        <Route path="/cases/:caseId/:tab?" element={<CaseWorkspacePage />} />
      </Routes>
      <Where />
    </MemoryRouter>,
  )
}

beforeEach(() => {
  vi.mocked(api.getCases).mockResolvedValue([SUMMARY])
  vi.mocked(api.getCase).mockResolvedValue(CASE)
  vi.mocked(api.getChecklist).mockResolvedValue(CHECKLIST)
  vi.mocked(api.getDocuments).mockResolvedValue([DOCUMENT])
  vi.mocked(api.getCaseFields).mockResolvedValue([AREA, NAME])
})

afterEach(() => {
  vi.useRealTimers()
})

describe('cases list', () => {
  it('lists the notary cases, each linking to its workspace', async () => {
    renderAt('/cases')
    const link = await screen.findByRole('link', { name: /NTR-2026-001/ })
    expect(link).toHaveAttribute('href', '/cases/1')
    expect(within(link).getByText('Waiting on seller')).toBeInTheDocument()
  })

  it('says so when there are no cases', async () => {
    vi.mocked(api.getCases).mockResolvedValueOnce([])
    renderAt('/cases')
    expect(await screen.findByText('No cases yet. Accepted booking requests become cases.')).toBeInTheDocument()
  })

  it('shows the real error when the cases fail to load', async () => {
    vi.mocked(api.getCases).mockRejectedValueOnce(new ApiError(500, 'Database down'))
    renderAt('/cases')
    expect(await screen.findByText('Database down')).toBeInTheDocument()
  })
})

describe('case workspace', () => {
  it('shows the case header and switches tabs through the URL', async () => {
    renderAt('/cases/1')
    expect(await screen.findByRole('heading', { name: 'NTR-2026-001' })).toBeInTheDocument()
    expect(screen.getByText(/Andrei Popa \(Seller\)/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Documents' })).toHaveAttribute('aria-current', 'page')
    fireEvent.click(screen.getByRole('link', { name: 'Case form' }))
    expect(screen.getByTestId('where')).toHaveTextContent('/cases/1/form')
    expect(await screen.findByText('68.20')).toBeInTheDocument()
  })

  it('shows the real error for a case the notary cannot open', async () => {
    vi.mocked(api.getCase).mockRejectedValue(new ApiError(404, 'No such case'))
    renderAt('/cases/99')
    expect(await screen.findByText('No such case')).toBeInTheDocument()
  })

  it('lists the checklist and the documents, with a link to each file', async () => {
    renderAt('/cases/1/documents')
    expect(await screen.findByText('Missing')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Open/ })).toHaveAttribute('href', '/api/documents/4/file')
    expect(screen.getByText('v2 (replaces 1 older version)')).toBeInTheDocument()
  })

  it('keeps polling what the agent read while the panel is open', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    vi.mocked(api.getDocumentFields).mockResolvedValueOnce([]).mockResolvedValue(AREA.sources)
    renderAt('/cases/1/documents')
    fireEvent.click(await screen.findByRole('button', { name: /What the agent read/ }))
    expect(await screen.findByText('Nothing read from this document yet.')).toBeInTheDocument()
    await act(() => vi.advanceTimersByTimeAsync(10_000))
    expect(await screen.findByText('Area (m²)')).toBeInTheDocument()
  })

  it('lists only the current version of each document', async () => {
    vi.mocked(api.getDocuments).mockResolvedValue([DOCUMENT, { ...DOCUMENT, id: 3, version: 1, is_current: false }])
    renderAt('/cases/1/documents')
    expect(await screen.findAllByRole('link', { name: /Open/ })).toHaveLength(1)
  })

  it('shows what the agent read in a document, with page and quote', async () => {
    vi.mocked(api.getDocumentFields).mockResolvedValue(AREA.sources)
    renderAt('/cases/1/documents')
    fireEvent.click(await screen.findByRole('button', { name: /What the agent read/ }))
    expect(await screen.findByText('Area (m²)')).toBeInTheDocument()
    expect(screen.getByText(/page 1: “Suprafața utilă: 68,20 mp”/)).toBeInTheDocument()
  })

  it('uploads a document with its type and side, then reloads the lists', async () => {
    vi.mocked(api.uploadDocument).mockResolvedValue({ ...DOCUMENT, version: 3 })
    renderAt('/cases/1/documents')
    await screen.findByText('Missing')
    fireEvent.change(screen.getByLabelText('Document'), { target: { value: 'fiscal_certificate' } })
    fireEvent.change(screen.getByLabelText('From'), { target: { value: 'seller' } })
    const file = new File(['%PDF'], 'fiscal.pdf', { type: 'application/pdf' })
    fireEvent.change(screen.getByLabelText('File'), { target: { files: [file] } })
    fireEvent.click(screen.getByRole('button', { name: 'Upload' }))
    expect(await screen.findByText('Uploaded as version 3. The office agent is reading it.')).toBeInTheDocument()
    expect(api.uploadDocument).toHaveBeenCalledWith(1, 'fiscal_certificate', 'seller', file)
    expect(api.getDocuments).toHaveBeenCalledTimes(2)
  })

  it('says so when a checklist refresh fails, keeping the last checklist', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    vi.mocked(api.getChecklist).mockResolvedValueOnce(CHECKLIST).mockRejectedValue(new Error('Network down'))
    renderAt('/cases/1/documents')
    expect(await screen.findByText('Missing')).toBeInTheDocument()
    await act(() => vi.advanceTimersByTimeAsync(10_000))
    expect(await screen.findByText("Couldn't refresh: Network down. Showing the last data.")).toBeInTheDocument()
    expect(screen.getByText('Missing')).toBeInTheDocument()
  })

  it('shows why an upload failed', async () => {
    vi.mocked(api.uploadDocument).mockRejectedValue(new ApiError(415, 'Only PDF, JPEG or PNG'))
    renderAt('/cases/1/documents')
    await screen.findByText('Missing')
    fireEvent.change(screen.getByLabelText('File'), { target: { files: [new File(['x'], 'a.txt')] } })
    fireEvent.click(screen.getByRole('button', { name: 'Upload' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Upload failed: Only PDF, JPEG or PNG')
  })
})

describe('case form', () => {
  it('shows each value with its source and status', async () => {
    renderAt('/cases/1/form')
    expect(await screen.findByText('68.20')).toBeInTheDocument()
    expect(screen.getByText(/Land registry extract, page 1: “Suprafața utilă: 68,20 mp”/)).toBeInTheDocument()
    expect(screen.getByText('Out of date')).toBeInTheDocument()
    expect(screen.getByText('Read in 1 document')).toBeInTheDocument()
  })

  it('confirms one value and reloads the form', async () => {
    vi.mocked(api.confirmField).mockResolvedValue({ ...AREA, status: 'confirmed' })
    renderAt('/cases/1/form')
    await screen.findByText('68.20')
    fireEvent.click(screen.getAllByRole('button', { name: 'Confirm' })[0])
    expect(api.confirmField).toHaveBeenCalledWith(10)
    await vi.waitFor(() => expect(api.getCaseFields).toHaveBeenCalledTimes(2))
  })

  it('confirms every clean value at once and says how many', async () => {
    vi.mocked(api.confirmCleanFields).mockResolvedValue(1)
    vi.mocked(api.getCaseFields).mockResolvedValueOnce([AREA, NAME]).mockResolvedValue([{ ...AREA, status: 'confirmed' }, NAME])
    renderAt('/cases/1/form')
    fireEvent.click(await screen.findByRole('button', { name: 'Confirm all clean fields' }))
    expect(await screen.findByText('Confirmed 1 value.')).toBeInTheDocument()
  })

  it('asks again when new clean values arrive after confirming the others', async () => {
    vi.mocked(api.confirmCleanFields).mockResolvedValue(1)
    vi.mocked(api.getCaseFields)
      .mockResolvedValueOnce([AREA, NAME])
      .mockResolvedValue([{ ...AREA, status: 'confirmed' }, { ...AREA, id: 12, field_key: 'property.rooms' }, NAME])
    renderAt('/cases/1/form')
    fireEvent.click(await screen.findByRole('button', { name: 'Confirm all clean fields' }))
    expect(await screen.findByText('1 fields match in two documents with no conflict.')).toBeInTheDocument()
    expect(screen.queryByText('Confirmed 1 value.')).not.toBeInTheDocument()
  })

  it("says so when the documents' names can't be loaded", async () => {
    vi.mocked(api.getDocuments).mockRejectedValue(new Error('Network down'))
    renderAt('/cases/1/form')
    expect(await screen.findByText("Couldn't load the documents' names: Network down")).toBeInTheDocument()
  })

  it('says what to do when nothing was read yet', async () => {
    vi.mocked(api.getCaseFields).mockResolvedValue([])
    renderAt('/cases/1/form')
    expect(
      await screen.findByText('Nothing read yet: upload documents and the office agent fills this in.'),
    ).toBeInTheDocument()
  })
})
