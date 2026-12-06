import { fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import * as api from '@/lib/api'
import { ApiError, type Booking, type Slot, type User } from '@/lib/api'
import { SessionContext, type Session } from '@/lib/session'
import BookingPage from '@/pages/BookingPage'

// GET /api/slots and POST /api/bookings, shaped like contracts/openapi.json. Today is Monday 2026-12-07.
const SELLER: User = { id: 2, username: 'seller', display_name: 'Andrei Popa', role: 'seller' }
const BUYER: User = { id: 3, username: 'buyer', display_name: 'Maria Dumitru', role: 'buyer' }
const MONDAY_10: Slot = { start: '2026-12-07T08:00:00Z', end: '2026-12-07T09:00:00Z' } // 10:00 in Bucharest
const TUESDAY_11: Slot = { start: '2026-12-08T09:00:00Z', end: '2026-12-08T10:00:00Z' }
const BOOKED: Booking = {
  id: 9,
  party_role: 'seller',
  property_type: 'apartment',
  slot_start: TUESDAY_11.start,
  answers: {},
  requested_by_id: 2,
  contract_type: 'apartment_sale',
  status: 'pending',
  case_id: null,
  created_at: '2026-12-07T07:00:00Z',
}

vi.mock('@/lib/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@/lib/api')>()),
  getSlots: vi.fn(),
  createBooking: vi.fn(),
}))

function renderPage(user: User = SELLER) {
  const session: Session = { status: 'signedIn', user, signIn: vi.fn(), signOut: vi.fn() }
  render(
    <SessionContext.Provider value={session}>
      <MemoryRouter initialEntries={['/portal/book']}>
        <Routes>
          <Route path="/portal/book" element={<BookingPage />} />
          <Route path="/portal" element={<h1>Portal home</h1>} />
        </Routes>
      </MemoryRouter>
    </SessionContext.Provider>,
  )
}

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
  vi.setSystemTime(new Date('2026-12-07T06:00:00Z'))
  vi.mocked(api.getSlots).mockResolvedValue([MONDAY_10, TUESDAY_11])
})

afterEach(() => {
  vi.useRealTimers()
})

describe('booking', () => {
  it('shows this week Monday to Friday with the free hours under their day', async () => {
    renderPage()
    const tuesday = await screen.findByRole('group', { name: 'Tue, Dec 8' })
    expect(within(tuesday).getByRole('button', { name: '11:00 AM' })).toBeInTheDocument()
    expect(within(screen.getByRole('group', { name: 'Mon, Dec 7' })).getByRole('button', { name: '10:00 AM' })).toBeInTheDocument()
    expect(within(screen.getByRole('group', { name: 'Fri, Dec 11' })).getByText('No free hours')).toBeInTheDocument()
    expect(api.getSlots).toHaveBeenCalledWith('2026-12-07', '2026-12-11')
    expect(screen.getByRole('button', { name: /Previous week/ })).toBeDisabled()
  })

  it('moves to the next week', async () => {
    renderPage()
    await screen.findByRole('button', { name: '10:00 AM' })
    fireEvent.click(screen.getByRole('button', { name: /Next week/ }))
    await vi.waitFor(() => expect(api.getSlots).toHaveBeenLastCalledWith('2026-12-14', '2026-12-18'))
    expect(screen.getByRole('button', { name: /Previous week/ })).toBeEnabled()
  })

  it("shows the next week's load error, not the previous week's hours", async () => {
    renderPage()
    await screen.findByRole('button', { name: '10:00 AM' })
    vi.mocked(api.getSlots).mockRejectedValue(new ApiError(502, 'Bad gateway'))
    fireEvent.click(screen.getByRole('button', { name: /Next week/ }))
    expect(await screen.findByText('Bad gateway')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Try again' })).toBeInTheDocument()
    expect(screen.queryByText('No free hours')).not.toBeInTheDocument()
  })

  it('requests the picked hour with the property and the answers given, then goes back to the portal', async () => {
    vi.mocked(api.createBooking).mockResolvedValue(BOOKED)
    renderPage()
    const request = screen.getByRole('button', { name: 'Request this time' })
    expect(request).toBeDisabled()
    fireEvent.click(await screen.findByRole('button', { name: '11:00 AM' }))
    fireEvent.click(within(screen.getByRole('group', { name: 'Are you married?' })).getByRole('button', { name: 'Yes' }))
    fireEvent.click(
      within(screen.getByRole('group', { name: 'Is there a mortgage on the property?' })).getByRole('button', { name: 'No' }),
    )
    fireEvent.click(request)
    await vi.waitFor(() =>
      expect(api.createBooking).toHaveBeenCalledWith({
        party_role: 'seller',
        property_type: 'apartment',
        slot_start: TUESDAY_11.start,
        answers: { married: true, mortgage: false },
      }),
    )
    expect(await screen.findByRole('heading', { name: 'Portal home' })).toBeInTheDocument()
  })

  it('asks a buyer only about themselves', async () => {
    renderPage(BUYER)
    await screen.findByRole('group', { name: 'Are you married?' })
    expect(screen.queryByRole('group', { name: 'Is there a mortgage on the property?' })).not.toBeInTheDocument()
  })

  it('says so and reloads the free hours when the hour was taken meanwhile', async () => {
    vi.mocked(api.createBooking).mockRejectedValue(new ApiError(409, "That slot isn't free"))
    renderPage()
    fireEvent.click(await screen.findByRole('button', { name: '11:00 AM' }))
    vi.mocked(api.getSlots).mockResolvedValue([MONDAY_10])
    fireEvent.click(screen.getByRole('button', { name: 'Request this time' }))
    expect(await screen.findByText(/Someone took that hour just now/)).toBeInTheDocument()
    await vi.waitFor(() => expect(screen.queryByRole('button', { name: '11:00 AM' })).not.toBeInTheDocument())
    expect(screen.getByRole('button', { name: 'Request this time' })).toBeDisabled()
  })

  it('shows the real error when the request fails otherwise', async () => {
    vi.mocked(api.createBooking).mockRejectedValue(new ApiError(400, 'The slot needs a time zone'))
    renderPage()
    fireEvent.click(await screen.findByRole('button', { name: '10:00 AM' }))
    fireEvent.click(screen.getByRole('button', { name: 'Request this time' }))
    expect(await screen.findByText("Couldn't send your request: The slot needs a time zone")).toBeInTheDocument()
  })

  it('shows the real error when the free hours fail to load', async () => {
    vi.mocked(api.getSlots).mockRejectedValue(new ApiError(500, 'Database down'))
    renderPage()
    expect(await screen.findByText('Database down')).toBeInTheDocument()
  })

  it('starts at next week on a weekend', async () => {
    vi.setSystemTime(new Date('2026-12-06T10:00:00Z')) // Sunday
    renderPage()
    await vi.waitFor(() => expect(api.getSlots).toHaveBeenCalledWith('2026-12-07', '2026-12-11'))
  })

  it('says so when the week has no free hour', async () => {
    vi.mocked(api.getSlots).mockResolvedValue([])
    renderPage()
    expect(await screen.findByText('No free hours this week. Try the next one.')).toBeInTheDocument()
  })
})
