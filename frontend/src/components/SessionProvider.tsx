import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'

import { ApiError } from '@/lib/api'
import { SessionContext, type SessionState } from '@/lib/session'
// MOCK: remove when POST /api/auth/login, GET /api/me and POST /api/auth/logout exist;
// then import { login, getMe, logout } from '@/lib/api'
import { mockGetMe as getMe, mockLogin as login, mockLogout as logout } from '@/mocks/auth'

export default function SessionProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<SessionState>({ status: 'loading' })

  useEffect(() => {
    let active = true
    getMe()
      .then((user) => active && setState({ status: 'signedIn', user }))
      .catch((err: unknown) => {
        if (!active) return
        // 401 means nobody is signed in; anything else is a real problem to show (CLAUDE.md rule 6).
        if (err instanceof ApiError && err.status === 401) setState({ status: 'signedOut' })
        else setState({ status: 'error', message: err instanceof Error ? err.message : String(err) })
      })
    return () => {
      active = false
    }
  }, [])

  const signIn = useCallback(async (username: string) => {
    const user = await login(username)
    setState({ status: 'signedIn', user })
    return user
  }, [])

  const signOut = useCallback(async () => {
    await logout()
    setState({ status: 'signedOut' })
  }, [])

  const session = useMemo(() => ({ ...state, signIn, signOut }), [state, signIn, signOut])
  return <SessionContext.Provider value={session}>{children}</SessionContext.Provider>
}
