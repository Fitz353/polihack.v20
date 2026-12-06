import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { describe, expect, it, vi } from 'vitest'

import App from '@/App'

function mockHealth(status: number, body: unknown) {
  vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(JSON.stringify(body), { status }))
}

describe('App', () => {
  it('shows that the backend is up', async () => {
    mockHealth(200, { status: 'ok', database: 'ok' })
    render(
      <MemoryRouter initialEntries={['/health']}>
        <App />
      </MemoryRouter>,
    )
    expect(await screen.findByText('Backend and database are up.')).toBeInTheDocument()
  })

  it('shows the real error when the database is down', async () => {
    mockHealth(503, { status: 'error', database: 'unreachable: OSError' })
    render(
      <MemoryRouter initialEntries={['/health']}>
        <App />
      </MemoryRouter>,
    )
    expect(await screen.findByText('Backend problem: unreachable: OSError')).toBeInTheDocument()
  })
})
