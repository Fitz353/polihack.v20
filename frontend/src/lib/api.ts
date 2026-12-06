// Calls to our backend. Shapes follow contracts/openapi.json; errors carry the real status and detail
// so the UI can show what is actually broken (CLAUDE.md rule 6).

import type { Message } from '@ag-ui/client'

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
  // FastAPI validation errors (422) carry a list of {msg}; show those instead of a bare status.
  const message =
    typeof detail === 'string'
      ? detail
      : Array.isArray(detail) && detail.length > 0
        ? detail.map((item: { msg?: unknown }) => String(item?.msg ?? '')).join('; ')
        : `HTTP ${response.status}`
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

// Case workspace: the case, its checklist and documents, what the agent read, the case fields.

export type DocType =
  | 'id_card'
  | 'property_title'
  | 'land_registry_extract'
  | 'fiscal_certificate'
  | 'energy_certificate'
  | 'marriage_certificate'
  | 'owners_association_certificate'
  | 'utility_bill'
  | 'spouse_consent'
  | 'bank_consent'
// Every document type, in the order the upload and request forms offer them.
export const DOC_TYPES: DocType[] = [
  'id_card',
  'property_title',
  'land_registry_extract',
  'fiscal_certificate',
  'energy_certificate',
  'marriage_certificate',
  'owners_association_certificate',
  'utility_bill',
  'spouse_consent',
  'bank_consent',
]
export type DocParty = 'seller' | 'buyer' | 'seller_spouse' | 'buyer_spouse' | 'office'
export type FieldStatus = 'unconfirmed' | 'confirmed' | 'out_of_date'

export type Case = CaseSummary & {
  contract_type: string
  property_type: string
  notary_id: number
  facts: Record<string, unknown>
}

export type ChecklistItem = {
  doc_type: DocType
  from_party: DocParty
  phase: 'must_have' | 'later'
  validity_kind: string
  validity_amount: number | null
  status: 'missing' | 'uploaded' | 'expired'
  document_id: number | null
}

export type CaseDocument = {
  id: number
  case_id: number
  doc_type: DocType
  party: DocParty
  version: number
  is_current: boolean
  filename: string
  mime_type: string
  size_bytes: number
  uploaded_by_id: number
  created_at: string
}

export type ExtractedField = {
  id: number
  document_id: number
  field_key: string
  value: string
  page: number | null
  quote: string | null
}

export type CaseField = {
  id: number
  field_key: string
  value: string
  status: FieldStatus
  clean: boolean
  sources: ExtractedField[]
  confirmed_by_id: number | null
  confirmed_at: string | null
}

export function getCases(): Promise<CaseSummary[]> {
  return getJson<CaseSummary[]>('/api/cases')
}

export function getCase(caseId: number): Promise<Case> {
  return getJson<Case>(`/api/cases/${caseId}`)
}

export function getChecklist(caseId: number): Promise<ChecklistItem[]> {
  return getJson<ChecklistItem[]>(`/api/cases/${caseId}/checklist`)
}

export function getDocuments(caseId: number): Promise<CaseDocument[]> {
  return getJson<CaseDocument[]>(`/api/cases/${caseId}/documents`)
}

export function documentFileUrl(documentId: number): string {
  return `/api/documents/${documentId}/file`
}

export function getDocumentFields(documentId: number): Promise<ExtractedField[]> {
  return getJson<ExtractedField[]>(`/api/documents/${documentId}/fields`)
}

// A new upload of the same type and side becomes a new version; the office agent reads it in the background.
export function uploadDocument(caseId: number, docType: DocType, party: DocParty, file: File): Promise<CaseDocument> {
  const body = new FormData()
  body.append('file', file)
  body.append('doc_type', docType)
  body.append('party', party)
  return getJson<CaseDocument>(`/api/cases/${caseId}/documents`, { method: 'POST', body })
}

export function getCaseFields(caseId: number): Promise<CaseField[]> {
  return getJson<CaseField[]>(`/api/cases/${caseId}/fields`)
}

// With a value: the notary picks one of the values the field's documents were read with (a conflict).
export function confirmField(fieldId: number, value?: string): Promise<CaseField> {
  const init: RequestInit = { method: 'POST' }
  if (value !== undefined) {
    init.headers = { 'Content-Type': 'application/json' }
    init.body = JSON.stringify({ value })
  }
  return getJson<CaseField>(`/api/fields/${fieldId}/confirm`, init)
}

export async function confirmCleanFields(caseId: number): Promise<number> {
  const result = await getJson<{ confirmed: number }>(`/api/cases/${caseId}/fields/confirm-clean`, { method: 'POST' })
  return result.confirmed
}

// Case workspace, part 2: the checks, legal questions, requests to the clients and the draft.

export type CheckKey =
  | 'completeness'
  | 'owner_match'
  | 'area_match'
  | 'cadastral_match'
  | 'expiry'
  | 'marriage'
  | 'mortgage'
export type CheckStatus = 'passed' | 'missing' | 'conflict' | 'needs_review' | 'out_of_date'

export type CheckResult = {
  check_key: CheckKey
  status: CheckStatus
  details: Record<string, unknown>
  document_ids: number[]
  updated_at: string
}

export type LegalQuestion = {
  id: number
  case_id: number
  kind: 'spouse_consent' | 'mortgage'
  question: string
  status: 'open' | 'decided'
  decision: string | null
  decided_by_id: number | null
  decided_at: string | null
}

export type RequestKind = 'document' | 'clarification'

export type DocRequestCreate = {
  to_user_id: number
  kind: RequestKind
  doc_type: DocType | null
  message: string
  due_at: string | null
}

export type DocRequest = DocRequestCreate & {
  id: number
  case_id: number
  created_by_actor: Actor
  status: 'open' | 'answered' | 'cancelled'
  answer_text: string | null
  answer_document_id: number | null
  answered_at: string | null
  created_at: string
}

export type Draft = {
  id: number
  case_id: number
  version: number
  status: 'generated' | 'approved' | 'sent_back' | 'out_of_date'
  comment: string | null
  approved_by_id: number | null
  approved_at: string | null
  created_at: string
}

export type DraftBlocked = {
  unconfirmed_fields: string[]
  missing_placeholders: string[]
  open_legal_questions: number[]
}

// A 409 from POST /api/cases/{id}/drafts: the case isn't ready, and the body says what is missing.
export class DraftBlockedError extends Error {
  readonly blocked: DraftBlocked

  constructor(blocked: DraftBlocked) {
    super('The draft is blocked')
    this.name = 'DraftBlockedError'
    this.blocked = blocked
  }
}

export function getChecks(caseId: number): Promise<CheckResult[]> {
  return getJson<CheckResult[]>(`/api/cases/${caseId}/checks`)
}

export function runChecks(caseId: number): Promise<CheckResult[]> {
  return getJson<CheckResult[]>(`/api/cases/${caseId}/checks/run`, { method: 'POST' })
}

export function getLegalQuestions(caseId: number): Promise<LegalQuestion[]> {
  return getJson<LegalQuestion[]>(`/api/cases/${caseId}/legal-questions`)
}

export function decideLegalQuestion(questionId: number, decision: string): Promise<LegalQuestion> {
  return getJson<LegalQuestion>(`/api/legal-questions/${questionId}/decide`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ decision }),
  })
}

export function getRequests(caseId: number): Promise<DocRequest[]> {
  return getJson<DocRequest[]>(`/api/cases/${caseId}/requests`)
}

export function createRequest(caseId: number, request: DocRequestCreate): Promise<DocRequest> {
  return getJson<DocRequest>(`/api/cases/${caseId}/requests`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(request),
  })
}

// null: no draft generated yet (the endpoint answers 404).
export async function getCurrentDraft(caseId: number): Promise<Draft | null> {
  const response = await fetch(`/api/cases/${caseId}/drafts/current`)
  if (response.status === 404) return null
  if (!response.ok) throw await errorFrom(response)
  return (await response.json()) as Draft
}

export async function generateDraft(caseId: number): Promise<Draft> {
  const response = await fetch(`/api/cases/${caseId}/drafts`, { method: 'POST' })
  if (response.status === 409) throw new DraftBlockedError((await response.json()) as DraftBlocked)
  if (!response.ok) throw await errorFrom(response)
  return (await response.json()) as Draft
}

export function approveDraft(draftId: number): Promise<Draft> {
  return getJson<Draft>(`/api/drafts/${draftId}/approve`, { method: 'POST' })
}

export function sendBackDraft(draftId: number, comment: string): Promise<Draft> {
  return getJson<Draft>(`/api/drafts/${draftId}/send-back`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ comment }),
  })
}

export function draftFileUrl(draftId: number): string {
  return `/api/drafts/${draftId}/file`
}

// Client portal: the client's own booking requests, answers to the office's requests, and their own facts.

export type Booking = {
  id: number
  party_role: PartyRole
  property_type: string
  slot_start: string
  answers: Record<string, boolean | string>
  requested_by_id: number
  contract_type: string
  status: 'pending' | 'accepted' | 'declined'
  case_id: number | null
  created_at: string
}

// The notary sees the pending ones; a seller or buyer their own.
export function getBookings(): Promise<Booking[]> {
  return getJson<Booking[]>('/api/bookings')
}

// Only the client the request is addressed to, once: with a text or one of their own documents.
export function answerRequest(
  requestId: number,
  answer: { answer_text: string | null; answer_document_id: number | null },
): Promise<DocRequest> {
  return getJson<DocRequest>(`/api/requests/${requestId}/answer`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(answer),
  })
}

// A party's own yes/no answers (married, divorced; the seller also about the apartment); the checklist follows them.
export function setMyFacts(caseId: number, facts: Record<string, boolean>): Promise<Case> {
  return getJson<Case>(`/api/cases/${caseId}/parties/me/facts`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ facts }),
  })
}

// Booking: free 1-hour slots (Mon-Fri 9-17, Romanian time) and a request for one; the notary accepts or declines it.

export type Slot = { start: string; end: string }
export type PropertyType = 'apartment' | 'house'
export type BookingCreate = {
  party_role: PartyRole
  property_type: PropertyType
  slot_start: string
  answers: Record<string, boolean>
}

// Dates as YYYY-MM-DD, both included (at most 31 days).
export function getSlots(start: string, end: string): Promise<Slot[]> {
  return getJson<Slot[]>(`/api/slots?${new URLSearchParams({ start, end })}`)
}

// 409 when the slot was taken in the meantime.
export function createBooking(body: BookingCreate): Promise<Booking> {
  return getJson<Booking>('/api/bookings', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
}

// The office agent's chat (AG-UI at /api/agent, served by ag_ui_adk): its history and its paused tool calls.

export type PendingApproval = { call_id: string; tool: string; args: Record<string, unknown> }

// Open approvals of this thread, so the cards come back after a refresh.
export function getAgentApprovals(threadId: string): Promise<PendingApproval[]> {
  return getJson<PendingApproval[]>(`/api/agent/approvals?${new URLSearchParams({ thread_id: threadId })}`)
}

// The thread's messages so far (ag_ui_adk's /agents/state), to show the conversation again after a refresh.
export async function getAgentThread(threadId: string): Promise<Message[]> {
  const body = await getJson<{ messages?: Message[] }>('/api/agents/state', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ threadId }),
  })
  return body.messages ?? []
}

// The capability table, generated from the backend's permission policy (backend/app/policy.py).
export type Rule = 'allowed' | 'needs_approval' | 'user_only' | 'denied'
export type CapabilityRow = { capability: string; rules: Record<string, Rule> }

export function getCapabilities(): Promise<CapabilityRow[]> {
  return getJson<CapabilityRow[]>('/api/capabilities')
}

// The client's chat with their own assistant (agent 2), relayed by the backend over A2A as the logged-in client.
export type AssistantChatMessage = {
  id: string
  // office: a request the office's agent sent to this client's assistant.
  role: 'client' | 'assistant' | 'office'
  text: string | null
  tool: { name: string; status: 'running' | 'done' | 'error' | 'waiting' | 'rejected'; error: string | null } | null
  a2ui: Record<string, unknown>[] | null
}
// A step the assistant paused on until the client says yes or no (sending an answer to the office).
export type AssistantPending = { task_id: string; call_id: string; tool: string; args: Record<string, unknown> }
export type AssistantConversation = { messages: AssistantChatMessage[]; pending: AssistantPending | null }

// chat: one of the client's chats; null is their main chat, where the office's messages arrive.
const inChat = (path: string, chat: string | null) => (chat ? `${path}?${new URLSearchParams({ chat })}` : path)

export function getAssistantChat(chat: string | null = null): Promise<AssistantConversation> {
  return getJson<AssistantConversation>(inChat('/api/my-assistant/messages', chat))
}

export function sendAssistantMessage(text: string, chat: string | null = null): Promise<AssistantConversation> {
  return getJson<AssistantConversation>(inChat('/api/my-assistant/messages', chat), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text }),
  })
}

export function decideAssistantStep(
  pending: AssistantPending,
  confirmed: boolean,
  chat: string | null = null,
): Promise<AssistantConversation> {
  return getJson<AssistantConversation>(inChat('/api/my-assistant/confirmations', chat), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ task_id: pending.task_id, call_id: pending.call_id, confirmed }),
  })
}
