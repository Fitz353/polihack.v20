import { render, screen, within } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as api from '@/lib/api'
import CapabilitiesPage from '@/pages/CapabilitiesPage'

vi.mock('@/lib/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@/lib/api')>()),
  getCapabilities: vi.fn(),
}))

// GET /api/capabilities, shaped like contracts/openapi.json (generated from backend/app/policy.py).
const ROWS: api.CapabilityRow[] = [
  {
    capability: 'create_request',
    rules: {
      notary: 'allowed',
      seller: 'denied',
      buyer: 'denied',
      office_agent: 'needs_approval',
      client_assistant: 'denied',
      mcp_agent: 'needs_approval',
    },
  },
  {
    capability: 'confirm_fields',
    rules: {
      notary: 'allowed',
      seller: 'denied',
      buyer: 'denied',
      office_agent: 'user_only',
      client_assistant: 'denied',
      mcp_agent: 'user_only',
    },
  },
]

beforeEach(() => {
  vi.mocked(api.getCapabilities).mockResolvedValue(ROWS)
})

describe('capability page', () => {
  it('shows each capability with each actor’s rule', async () => {
    render(<CapabilitiesPage />)
    const row = (await screen.findByRole('rowheader', { name: 'Ask a client for something' })).closest('tr')!
    const cells = within(row).getAllByRole('cell').map((cell) => cell.textContent)
    expect(cells).toEqual(['Allowed', 'Not allowed', 'Not allowed', 'Needs approval', 'Not allowed', 'Needs approval'])
    expect(screen.getByRole('columnheader', { name: 'Office agent' })).toBeInTheDocument()
    expect(screen.getAllByText('The person only')).toHaveLength(2)
  })

  it('shows the real error when the table fails to load', async () => {
    vi.mocked(api.getCapabilities).mockRejectedValue(new Error('Network down'))
    render(<CapabilitiesPage />)
    expect(await screen.findByText("Couldn't load the capability table")).toBeInTheDocument()
    expect(screen.getByText(/Network down/)).toBeInTheDocument()
  })
})
