import { act, fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import App from '@/App'
import SessionProvider from '@/components/SessionProvider'
import i18n from '@/i18n'
import { ApiError } from '@/lib/api'
import * as auth from '@/mocks/auth'

function renderApp(path: string) {
  render(
    <MemoryRouter initialEntries={[path]}>
      <SessionProvider>
        <App />
      </SessionProvider>
    </MemoryRouter>,
  )
}

async function signInAs(username: string) {
  await auth.mockLogin(username)
}

afterEach(async () => {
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
    await signInAs('notary')
    renderApp('/')
    expect(await screen.findByRole('heading', { name: 'Dashboard' })).toBeInTheDocument()
    const nav = screen.getByRole('navigation', { name: 'Main' })
    expect(within(nav).getByRole('link', { name: 'Dashboard' })).toHaveAttribute('aria-current', 'page')
    expect(within(nav).getByRole('link', { name: 'Cases' })).toBeInTheDocument()
  })

  it('keeps a seller out of notary pages', async () => {
    await signInAs('seller')
    renderApp('/dashboard')
    expect(await screen.findByRole('heading', { name: 'Your portal' })).toBeInTheDocument()
  })

  it('View as signs in as another seeded user', async () => {
    await signInAs('notary')
    renderApp('/dashboard')
    const viewAs = await screen.findByRole('group', { name: 'View as' })
    fireEvent.click(within(viewAs).getByRole('button', { name: 'Buyer' }))
    expect(await screen.findByRole('heading', { name: 'Your portal' })).toBeInTheDocument()
    expect(within(viewAs).getByRole('button', { name: 'Buyer' })).toHaveAttribute('aria-pressed', 'true')
  })

  it('switches the language to Romanian and remembers it', async () => {
    await signInAs('notary')
    renderApp('/dashboard')
    const language = await screen.findByRole('group', { name: 'Language' })
    fireEvent.click(within(language).getByRole('button', { name: 'ro' }))
    expect(await screen.findByRole('heading', { name: 'Panou' })).toBeInTheDocument()
    expect(localStorage.getItem('notarly.language')).toBe('ro')
  })

  it('toggles dark mode and remembers it', async () => {
    await signInAs('notary')
    renderApp('/dashboard')
    fireEvent.click(await screen.findByRole('button', { name: 'Switch to dark mode' }))
    expect(document.documentElement).toHaveClass('dark')
    expect(localStorage.getItem('notarly.theme')).toBe('dark')
    expect(screen.getByRole('button', { name: 'Switch to light mode' })).toBeInTheDocument()
  })

  it('logs out back to the login page', async () => {
    await signInAs('notary')
    renderApp('/dashboard')
    const menu = await screen.findByRole('button', { name: 'Account menu' })
    fireEvent.pointerDown(menu, { button: 0, ctrlKey: false })
    fireEvent.click(await screen.findByRole('menuitem', { name: 'Log out' }))
    expect(await screen.findByLabelText('Username')).toBeInTheDocument()
    expect(sessionStorage.length).toBe(0)
  })

  it('shows the real error when checking the session fails', async () => {
    vi.spyOn(auth, 'mockGetMe').mockRejectedValue(new ApiError(501, 'Not built yet: Seceac'))
    renderApp('/dashboard')
    expect(await screen.findByRole('alert')).toHaveTextContent(
      "Couldn't check who is signed in: Not built yet: Seceac",
    )
  })
})
