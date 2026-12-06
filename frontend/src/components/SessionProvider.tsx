import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'

import { ApiError, getMe, login, logout } from '@/lib/api'
import { SessionContext, type SessionState } from '@/lib/session'

// Who the server says is signed in. 401 means nobody; anything else is a real problem to show (CLAUDE.md rule 6).
async function fromServer(): Promise<SessionState> {
  try {
    return { status: 'signedIn', user: await getMe() }
  } catch (err) {
    if (err instanceof ApiError && err.status === 401) return { status: 'signedOut' }
    return { status: 'error', message: err instanceof Error ? err.message : String(err) }
  }
}

export default function SessionProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<SessionState>({ status: 'loading' })

  useEffect(() => {
    let active = true
    void fromServer().then((next) => active && setState(next))
    return () => {
      active = false
    }
  }, [])

  const signIn = useCallback(
    async (username: string) => {
      try {
        const user = await login(username)
        setState({ status: 'signedIn', user })
        return user
      } catch (err) {
        setState(await fromServer()) // show whoever the server still has signed in, never a guess
        throw err
      }
    },
    [],
  )

  const signOut = useCallback(async () => {
    await logout()
    setState({ status: 'signedOut' })
  }, [])

  const session = useMemo(() => ({ ...state, signIn, signOut }), [state, signIn, signOut])
  return <SessionContext.Provider value={session}>{children}</SessionContext.Provider>
}
