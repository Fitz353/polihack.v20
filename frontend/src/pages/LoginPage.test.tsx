import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import SessionProvider from '@/components/SessionProvider'
import { ApiError, getMe, login as apiLogin } from '@/lib/api'
import LoginPage from '@/pages/LoginPage'

vi.mock('@/lib/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@/lib/api')>()),
  login: vi.fn(),
  getMe: vi.fn(),
  logout: vi.fn(),
}))
const login = vi.mocked(apiLogin)

function renderLogin() {
  render(
    <MemoryRouter initialEntries={['/login']}>
      <SessionProvider>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/dashboard" element={<p>Home page</p>} />
          <Route path="/portal" element={<p>Home page</p>} />
        </Routes>
      </SessionProvider>
    </MemoryRouter>,
  )
}

const notary = { id: 1, username: 'notary', display_name: 'Elena Marinescu', role: 'notary' } as const

describe('LoginPage', () => {
  beforeEach(() => {
    login.mockReset()
    vi.mocked(getMe).mockRejectedValue(new ApiError(401, 'Not logged in'))
  })

  it('signs in with the typed username and goes home', async () => {
    login.mockResolvedValue(notary)
    renderLogin()
    fireEvent.change(screen.getByLabelText('Username'), { target: { value: '  notary ' } })
    fireEvent.click(screen.getByRole('button', { name: 'Continue' }))
    expect(login).toHaveBeenCalledWith('notary')
    expect(await screen.findByText('Home page')).toBeInTheDocument()
  })

  it.each([
    ['Notary', 'notary'],
    ['Seller', 'seller'],
    ['Buyer', 'buyer'],
  ])('the %s demo button signs in as the seeded %s user', async (label, username) => {
    login.mockResolvedValue({ ...notary, username, role: username as 'notary' })
    renderLogin()
    fireEvent.click(screen.getByRole('button', { name: label }))
    expect(login).toHaveBeenCalledWith(username)
    expect(await screen.findByText('Home page')).toBeInTheDocument()
  })

  it('asks for a username without calling the API', async () => {
    renderLogin()
    fireEvent.click(screen.getByRole('button', { name: 'Continue' }))
    expect(screen.getByRole('alert')).toHaveTextContent('Enter your username.')
    expect(login).not.toHaveBeenCalled()
  })

  it('shows the real error when the endpoint is not built, and lets the user retry', async () => {
    login.mockRejectedValue(new ApiError(501, 'Not built yet: Seceac'))
    renderLogin()
    fireEvent.change(screen.getByLabelText('Username'), { target: { value: 'notary' } })
    fireEvent.click(screen.getByRole('button', { name: 'Continue' }))
    expect(await screen.findByRole('alert')).toHaveTextContent("Login isn't built yet: Not built yet: Seceac")
    expect(screen.getByRole('button', { name: 'Continue' })).toBeEnabled()
    expect(screen.queryByText('Home page')).not.toBeInTheDocument()
  })

  it('shows a network failure as it happened', async () => {
    login.mockRejectedValue(new TypeError('Failed to fetch'))
    renderLogin()
    fireEvent.click(screen.getByRole('button', { name: 'Buyer' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Sign-in failed: Failed to fetch')
  })

  it('says so when the username is unknown', async () => {
    login.mockRejectedValue(new ApiError(401, 'Unknown user: bob'))
    renderLogin()
    fireEvent.change(screen.getByLabelText('Username'), { target: { value: 'bob' } })
    fireEvent.click(screen.getByRole('button', { name: 'Continue' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('There is no user with that username.')
  })
})
