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
