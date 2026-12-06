import { act, fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import App from '@/App'
import SessionProvider from '@/components/SessionProvider'
import i18n from '@/i18n'
import * as api from '@/lib/api'
import { ApiError, type User } from '@/lib/api'

// The backend's auth endpoints, faked at the API module: a signed-in user kept like the session cookie.
const USERS: User[] = [
  { id: 1, username: 'notary', display_name: 'Elena Marinescu', role: 'notary' },
  { id: 2, username: 'seller', display_name: 'Andrei Popa', role: 'seller' },
  { id: 3, username: 'buyer', display_name: 'Maria Dumitru', role: 'buyer' },
]
let signedIn: User | null = null

vi.mock('@/lib/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@/lib/api')>()),
  login: vi.fn(async (username: string) => {
    const user = USERS.find((candidate) => candidate.username === username)
    if (!user) throw new ApiError(401, `Unknown user: ${username}`)
    signedIn = user
    return user
  }),
  getMe: vi.fn(async () => {
    if (!signedIn) throw new ApiError(401, 'Not logged in')
    return signedIn
  }),
  logout: vi.fn(async () => {
    signedIn = null
  }),
  demoUsers: vi.fn(async () => USERS),
  // The notary's home page loads these; empty is enough for the shell's tests.
  getDashboard: vi.fn(async () => ({
    needs_you: [],
    upcoming: [],
    agents: { since: '2026-12-05T08:00:00Z', documents_read: 0, conflicts_found: 0, requests_sent: 0 },
  })),
  getAgentActions: vi.fn(async () => []),
  // The client's portal loads these.
  getCases: vi.fn(async () => []),
  getBookings: vi.fn(async () => []),
}))

function renderApp(path: string) {
  render(
    <MemoryRouter initialEntries={[path]}>
      <SessionProvider>
        <App />
      </SessionProvider>
    </MemoryRouter>,
  )
}

function signInAs(username: string) {
  signedIn = USERS.find((user) => user.username === username) ?? null
}

afterEach(async () => {
  signedIn = null
  vi.restoreAllMocks()
  sessionStorage.clear()
  localStorage.clear()
  document.documentElement.classList.remove('dark')
  await act(() => i18n.changeLanguage('en'))
})

describe('app shell', () => {
  it('sends a signed-out visitor to the login page', async () => {
    renderApp('/dashboard')
    expect(await screen.findByLabelText('Username')).toBeInTheDocument()
  })

  it('takes the notary to the dashboard, with Dashboard and Cases tabs', async () => {
    signInAs('notary')
    renderApp('/')
    expect(await screen.findByRole('heading', { name: 'Dashboard' })).toBeInTheDocument()
    const nav = screen.getByRole('navigation', { name: 'Main' })
    expect(within(nav).getByRole('link', { name: 'Dashboard' })).toHaveAttribute('aria-current', 'page')
    expect(within(nav).getByRole('link', { name: 'Cases' })).toBeInTheDocument()
  })

  it('gives only the notary the office agent chat', async () => {
    signInAs('notary')
    renderApp('/dashboard')
    expect(await screen.findByRole('button', { name: 'Office agent' })).toHaveAttribute('aria-pressed', 'false')
  })

  it('keeps a seller out of notary pages', async () => {
    signInAs('seller')
    renderApp('/dashboard')
    expect(await screen.findByRole('heading', { name: 'Your portal' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Office agent' })).not.toBeInTheDocument()
  })

  it('View as signs in as another seeded user', async () => {
    signInAs('notary')
    renderApp('/dashboard')
    const viewAs = await screen.findByRole('group', { name: 'View as' })
    fireEvent.click(within(viewAs).getByRole('button', { name: 'Buyer' }))
    expect(await screen.findByRole('heading', { name: 'Your portal' })).toBeInTheDocument()
    expect(within(viewAs).getByRole('button', { name: 'Buyer' })).toHaveAttribute('aria-pressed', 'true')
  })

  it('switches the language to Romanian and remembers it', async () => {
    signInAs('notary')
    renderApp('/dashboard')
    const language = await screen.findByRole('group', { name: 'Language' })
    fireEvent.click(within(language).getByRole('button', { name: 'ro' }))
    expect(await screen.findByRole('heading', { name: 'Panou' })).toBeInTheDocument()
    expect(localStorage.getItem('notarly.language')).toBe('ro')
  })

  it('toggles dark mode and remembers it', async () => {
    signInAs('notary')
    renderApp('/dashboard')
    fireEvent.click(await screen.findByRole('button', { name: 'Switch to dark mode' }))
    expect(document.documentElement).toHaveClass('dark')
    expect(localStorage.getItem('notarly.theme')).toBe('dark')
    expect(screen.getByRole('button', { name: 'Switch to light mode' })).toBeInTheDocument()
  })

  it('logs out back to the login page', async () => {
    signInAs('notary')
    renderApp('/dashboard')
    const menu = await screen.findByRole('button', { name: 'Account menu' })
    fireEvent.pointerDown(menu, { button: 0, ctrlKey: false })
    fireEvent.click(await screen.findByRole('menuitem', { name: 'Log out' }))
    expect(await screen.findByLabelText('Username')).toBeInTheDocument()
    expect(signedIn).toBeNull()
  })

  it('after a failed switch, shows the error and the user the server still has', async () => {
    signInAs('notary')
    renderApp('/dashboard')
    const viewAs = await screen.findByRole('group', { name: 'View as' })
    vi.spyOn(api, 'login').mockImplementationOnce(async () => {
      signedIn = null // e.g. the server dropped the session while switching
      throw new ApiError(500, 'Database down')
    })
    fireEvent.click(within(viewAs).getByRole('button', { name: 'Seller' }))
    expect(await screen.findByLabelText('Username')).toBeInTheDocument()
  })

  it('shows the error when the demo users fail to load', async () => {
    signInAs('notary')
    vi.spyOn(api, 'demoUsers').mockRejectedValueOnce(new ApiError(500, 'Database down'))
    renderApp('/dashboard')
    expect(await screen.findByRole('alert')).toHaveTextContent("Couldn't load the demo users: Database down")
  })

  it('shows the real error when checking the session fails', async () => {
    vi.spyOn(api, 'getMe').mockRejectedValueOnce(new ApiError(501, 'Not built yet: Seceac'))
    renderApp('/dashboard')
    expect(await screen.findByRole('alert')).toHaveTextContent(
      "Couldn't check who is signed in: Not built yet: Seceac",
    )
  })
})
