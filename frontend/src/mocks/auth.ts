// MOCK: remove when POST /api/auth/login exists (Phase 1, Seceac)
// Shaped like the User schema in contracts/openapi.json; the users match backend/app/seed.py.
// When the endpoint lands, LoginPage imports `login` from '@/lib/api' instead and this file is deleted.
import { ApiError, type User } from '@/lib/api'

const SEEDED_USERS: User[] = [
  { id: 1, username: 'notary', display_name: 'Elena Marinescu', role: 'notary' },
  { id: 2, username: 'seller', display_name: 'Andrei Popa', role: 'seller' },
  { id: 3, username: 'buyer', display_name: 'Maria Dumitru', role: 'buyer' },
]

export async function mockLogin(username: string): Promise<User> {
  const user = SEEDED_USERS.find((candidate) => candidate.username === username)
  if (!user) throw new ApiError(401, `Unknown user: ${username}`)
  return user
}
