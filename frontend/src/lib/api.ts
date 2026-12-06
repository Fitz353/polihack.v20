// Calls to our backend. Shapes follow contracts/openapi.json; errors carry the real status and detail
// so the UI can show what is actually broken (CLAUDE.md rule 6).

export type Role = 'notary' | 'seller' | 'buyer'

export type User = {
  id: number
  username: string
  display_name: string
  role: Role
}

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

async function errorFrom(response: Response): Promise<ApiError> {
  const body: unknown = await response.json().catch(() => null)
  const detail = body && typeof body === 'object' && 'detail' in body ? body.detail : null
  const message = typeof detail === 'string' ? detail : `HTTP ${response.status}`
  return new ApiError(response.status, message)
}

export async function login(username: string): Promise<User> {
  const response = await fetch('/api/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username }),
  })
  if (!response.ok) throw await errorFrom(response)
  return (await response.json()) as User
}

export async function getMe(): Promise<User> {
  const response = await fetch('/api/me')
  if (!response.ok) throw await errorFrom(response)
  return (await response.json()) as User
}

// The seeded users the demo "View as" switcher offers (backend/app/seed.py).
export async function demoUsers(): Promise<User[]> {
  const response = await fetch('/api/auth/users')
  if (!response.ok) throw await errorFrom(response)
  return (await response.json()) as User[]
}

export async function logout(): Promise<void> {
  const response = await fetch('/api/auth/logout', { method: 'POST' })
  if (!response.ok) throw await errorFrom(response)
}

// Notary dashboard (GET /api/dashboard) and the agents' audit trail (GET /api/agent-actions).

export type PartyRole = 'seller' | 'buyer'
export type CaseStatus = 'open' | 'approved' | 'cancelled'
export type Actor = 'notary' | 'seller' | 'buyer' | 'office_agent' | 'client_assistant' | 'mcp_agent'
export type Approval = 'not_needed' | 'pending' | 'approved' | 'rejected'

export type Party = {
  user_id: number
  display_name: string
  party_role: PartyRole
}

export type NeedsYou = {
  kind: 'booking' | 'fields_to_confirm' | 'legal_question' | 'draft_to_approve'
  ref_id: number
  case_id: number | null
  title: string
  appointment_at: string | null
  outside_hours: boolean
}

export type CaseSummary = {
  id: number
  number: string
  status: CaseStatus
  appointment_at: string | null
  parties: Party[]
  reason: string
}

export type AgentSummary = {
  since: string
  documents_read: number
  conflicts_found: number
  requests_sent: number
}

export type Dashboard = {
  needs_you: NeedsYou[]
  upcoming: CaseSummary[]
  agents: AgentSummary
}

export type AgentAction = {
  id: number
  actor: Actor
  on_behalf_of_user_id: number | null
  case_id: number | null
  thread_id: string | null
  tool: string
  args: Record<string, unknown>
  approval: Approval
  result: Record<string, unknown> | null
  error: string | null
  created_at: string
}

async function getJson<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init)
  if (!response.ok) throw await errorFrom(response)
  return (await response.json()) as T
}

export function getDashboard(): Promise<Dashboard> {
  return getJson<Dashboard>('/api/dashboard')
}

// Newest first, every action on the notary's own cases.
export function getAgentActions(): Promise<AgentAction[]> {
  return getJson<AgentAction[]>('/api/agent-actions')
}

// Accepting creates the case; the response is the new case, which the dashboard picks up on reload.
export async function acceptBooking(bookingId: number): Promise<void> {
  await getJson<unknown>(`/api/bookings/${bookingId}/accept`, { method: 'POST' })
}

export async function declineBooking(bookingId: number): Promise<void> {
  await getJson<unknown>(`/api/bookings/${bookingId}/decline`, { method: 'POST' })
}
