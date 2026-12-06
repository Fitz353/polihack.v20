// MOCK: remove when POST /api/auth/login, GET /api/me and POST /api/auth/logout exist (Phase 1, Seceac)
// Shaped like the User schema in contracts/openapi.json; the users match backend/app/seed.py.
// The real session is a cookie; this mock keeps the signed-in user in sessionStorage instead.
// When the endpoints land, src/lib/session.tsx imports login, getMe and logout from '@/lib/api' and this file goes.
import { ApiError, type User } from '@/lib/api'

const SEEDED_USERS: User[] = [
  { id: 1, username: 'notary', display_name: 'Elena Marinescu', role: 'notary' },
  { id: 2, username: 'seller', display_name: 'Andrei Popa', role: 'seller' },
  { id: 3, username: 'buyer', display_name: 'Maria Dumitru', role: 'buyer' },
]

const KEY = 'notarly.mockSession'

export async function mockLogin(username: string): Promise<User> {
  const user = SEEDED_USERS.find((candidate) => candidate.username === username)
  if (!user) throw new ApiError(401, `Unknown user: ${username}`)
  sessionStorage.setItem(KEY, user.username)
  return user
}

export async function mockGetMe(): Promise<User> {
  const user = SEEDED_USERS.find((candidate) => candidate.username === sessionStorage.getItem(KEY))
  if (!user) throw new ApiError(401, 'Not logged in')
  return user
}

export async function mockLogout(): Promise<void> {
  sessionStorage.removeItem(KEY)
}
