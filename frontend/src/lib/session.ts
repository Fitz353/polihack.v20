// Who is signed in, for the whole app. SessionProvider (components/SessionProvider.tsx) fills it from GET /api/me.
import { createContext, useContext } from 'react'

import type { Role, User } from '@/lib/api'

export type SessionState =
  | { status: 'loading' }
  | { status: 'signedIn'; user: User }
  | { status: 'signedOut' }
  | { status: 'error'; message: string }

export type Session = SessionState & {
  signIn: (username: string) => Promise<User>
  signOut: () => Promise<void>
}

export const SessionContext = createContext<Session | null>(null)

export function useSession(): Session {
  const session = useContext(SessionContext)
  if (!session) throw new Error('useSession must be used inside SessionProvider')
  return session
}

export function homeFor(role: Role): string {
  return role === 'notary' ? '/dashboard' : '/portal'
}
