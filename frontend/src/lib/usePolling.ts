import { useCallback, useEffect, useRef, useState } from 'react'

export type Polled<T> = {
  data: T | null
  // The last failure: a failed poll keeps the data it had and reports the error next to it.
  error: string | null
  loading: boolean
  reload: () => Promise<void>
}

// Loads now, then again every `intervalMs` while the tab is visible (a hidden tab skips its polls and
// catches up when it comes back).
export function usePolling<T>(load: () => Promise<T>, intervalMs: number): Polled<T> {
  const [state, setState] = useState<Omit<Polled<T>, 'reload'>>({ data: null, error: null, loading: true })
  const mounted = useRef(true)
  // Only the latest load may set state: an older, slower one must not overwrite newer data.
  const latest = useRef(0)

  const reload = useCallback(
    () => {
      const id = ++latest.current
      const current = () => mounted.current && id === latest.current
      return load().then(
        (data) => {
          if (current()) setState({ data, error: null, loading: false })
        },
        (err: unknown) => {
          const error = err instanceof Error ? err.message : String(err)
          if (current()) setState((previous) => ({ ...previous, error, loading: false }))
        },
      )
    },
    [load],
  )

  useEffect(() => {
    mounted.current = true
    const poll = () => {
      if (document.visibilityState !== 'hidden') void reload()
    }
    poll()
    const timer = setInterval(poll, intervalMs)
    document.addEventListener('visibilitychange', poll)
    return () => {
      mounted.current = false
      clearInterval(timer)
      document.removeEventListener('visibilitychange', poll)
    }
  }, [reload, intervalMs])

  return { ...state, reload }
}
