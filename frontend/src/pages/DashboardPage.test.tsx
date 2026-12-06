import { act, fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import * as api from '@/lib/api'
import { ApiError, type AgentAction, type Dashboard } from '@/lib/api'
import DashboardPage from '@/pages/DashboardPage'

// GET /api/dashboard and GET /api/agent-actions, shaped like contracts/openapi.json.
const DASHBOARD: Dashboard = {
  needs_you: [
    {
      kind: 'booking',
      ref_id: 7,
      case_id: null,
      title: 'Booking request: apartment',
      appointment_at: '2026-12-08T08:00:00Z',
      outside_hours: true,
    },
    {
      kind: 'fields_to_confirm',
      ref_id: 1,
      case_id: 1,
      title: 'NTR-2026-001: 4 values to confirm',
      appointment_at: '2026-12-07T08:00:00Z',
      outside_hours: false,
    },
  ],
  upcoming: [
    {
      id: 1,
      number: 'NTR-2026-001',
      status: 'open',
      appointment_at: '2026-12-07T08:00:00Z',
      parties: [
        { user_id: 2, display_name: 'Andrei Popa', party_role: 'seller' },
        { user_id: 3, display_name: 'Maria Dumitru', party_role: 'buyer' },
      ],
      reason: 'Blocked: fiscal certificate missing',
    },
  ],
  agents: { since: '2026-12-05T08:00:00Z', documents_read: 3, conflicts_found: 1, requests_sent: 2 },
}

function action(overrides: Partial<AgentAction>): AgentAction {
  return {
    id: 1,
    actor: 'office_agent',
    on_behalf_of_user_id: null,
    case_id: 1,
    thread_id: null,
    tool: 'read_document',
    args: {},
    approval: 'not_needed',
    result: {},
    error: null,
    created_at: new Date().toISOString(),
    ...overrides,
  }
}

const EMPTY: Dashboard = { ...DASHBOARD, needs_you: [], upcoming: [] }

vi.mock('@/lib/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@/lib/api')>()),
  getDashboard: vi.fn(),
  getAgentActions: vi.fn(),
  acceptBooking: vi.fn(),
  declineBooking: vi.fn(),
}))

function renderPage() {
  render(
    <MemoryRouter>
      <DashboardPage />
    </MemoryRouter>,
  )
}

beforeEach(() => {
  vi.mocked(api.getDashboard).mockResolvedValue(DASHBOARD)
  vi.mocked(api.getAgentActions).mockResolvedValue([])
})

afterEach(() => {
  vi.useRealTimers()
})

describe('notary dashboard', () => {
  it('shows what needs the notary, the upcoming appointments and the agents summary', async () => {
    renderPage()
    const needsYou = (await screen.findByText('Needs you')).closest('[data-slot="card"]') as HTMLElement
    expect(within(needsYou).getByText('Booking request: apartment')).toBeInTheDocument()
    expect(within(needsYou).getByText('Came in outside hours')).toBeInTheDocument()
    expect(within(needsYou).getByRole('link', { name: 'Open' })).toHaveAttribute('href', '/cases/1')

    const upcoming = screen.getByText('Upcoming appointments').closest('[data-slot="card"]') as HTMLElement
    expect(within(upcoming).getByText('NTR-2026-001')).toBeInTheDocument()
    expect(within(upcoming).getByText('Andrei Popa · Maria Dumitru')).toBeInTheDocument()
    expect(within(upcoming).getByText('Blocked: fiscal certificate missing')).toBeInTheDocument()

    expect(
      screen.getByText('Last 24 h: 3 documents read · 1 conflict found · 2 requests sent'),
    ).toBeInTheDocument()
  })

  it('says so when nothing waits, nothing is booked and the agents did nothing', async () => {
    vi.mocked(api.getDashboard).mockResolvedValue(EMPTY)
    renderPage()
    expect(await screen.findByText('Nothing waits on you.')).toBeInTheDocument()
    expect(screen.getByText('No appointments booked.')).toBeInTheDocument()
    expect(await screen.findByText("The agents haven't done anything yet.")).toBeInTheDocument()
  })

  it('shows the real error when the dashboard fails, and Try again reloads it', async () => {
    vi.mocked(api.getDashboard).mockRejectedValueOnce(new ApiError(500, 'Database down'))
    renderPage()
    expect(await screen.findByText('Database down')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Try again' }))
    expect(await screen.findByText('Booking request: apartment')).toBeInTheDocument()
  })

  it('accepts a booking request and reloads the dashboard', async () => {
    vi.mocked(api.acceptBooking).mockResolvedValue()
    renderPage()
    fireEvent.click(await screen.findByRole('button', { name: 'Accept' }))
    expect(api.acceptBooking).toHaveBeenCalledWith(7)
    await vi.waitFor(() => expect(api.getDashboard).toHaveBeenCalledTimes(2))
  })

  it('a slower, older poll does not bring back a booking already accepted', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    vi.mocked(api.acceptBooking).mockResolvedValue()
    let resolveSlowPoll: (value: Dashboard) => void = () => {}
    vi.mocked(api.getDashboard)
      .mockResolvedValueOnce(DASHBOARD) // first load
      .mockReturnValueOnce(new Promise((resolve) => (resolveSlowPoll = resolve))) // the 15 s poll, still running
      .mockResolvedValueOnce(EMPTY) // the reload after Accept
    renderPage()
    const accept = await screen.findByRole('button', { name: 'Accept' })
    await act(() => vi.advanceTimersByTimeAsync(15_000))
    fireEvent.click(accept)
    expect(await screen.findByText('Nothing waits on you.')).toBeInTheDocument()
    await act(async () => resolveSlowPoll(DASHBOARD))
    expect(screen.queryByRole('button', { name: 'Accept' })).not.toBeInTheDocument()
  })

  it('shows why a booking decision failed on its row', async () => {
    vi.mocked(api.declineBooking).mockRejectedValue(new ApiError(409, 'Booking already decided'))
    renderPage()
    fireEvent.click(await screen.findByRole('button', { name: 'Decline' }))
    expect(await screen.findByRole('alert')).toHaveTextContent(
      "Couldn't save your decision: Booking already decided",
    )
  })

  it('lists the agents actions with their case, approval and error', async () => {
    vi.mocked(api.getAgentActions).mockResolvedValue([
      action({ id: 3, tool: 'create_request', approval: 'pending' }),
      action({ id: 2, tool: 'notify_assistant', error: 'ConnectError: agent 2 is down', case_id: 9 }),
      action({ id: 1, tool: 'something_new', actor: 'client_assistant' }),
    ])
    renderPage()
    expect(await screen.findByText('Sent a request to a client')).toBeInTheDocument()
    expect(screen.getByText('Waiting for approval')).toBeInTheDocument()
    expect(screen.getByText('ConnectError: agent 2 is down')).toBeInTheDocument()
    expect(screen.getByText('Case #9')).toBeInTheDocument()
    expect(screen.getByText('something_new')).toBeInTheDocument()
    expect(await screen.findAllByText('NTR-2026-001')).toHaveLength(3)
  })

  it('picks up a new agent action on the next poll', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    vi.mocked(api.getAgentActions)
      .mockResolvedValueOnce([])
      .mockResolvedValue([action({ id: 5, tool: 'run_checks' })])
    renderPage()
    expect(await screen.findByText("The agents haven't done anything yet.")).toBeInTheDocument()
    await act(() => vi.advanceTimersByTimeAsync(5_000))
    expect(await screen.findByText('Ran the checks')).toBeInTheDocument()
  })

  it('keeps the last feed and shows the error when a poll fails', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    vi.mocked(api.getAgentActions)
      .mockResolvedValueOnce([action({ id: 5, tool: 'run_checks' })])
      .mockRejectedValue(new ApiError(502, 'Bad gateway'))
    renderPage()
    expect(await screen.findByText('Ran the checks')).toBeInTheDocument()
    await act(() => vi.advanceTimersByTimeAsync(5_000))
    expect(await screen.findByText("Couldn't refresh the feed: Bad gateway")).toBeInTheDocument()
    expect(screen.getByText('Ran the checks')).toBeInTheDocument()
  })
})
