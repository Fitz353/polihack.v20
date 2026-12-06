import { act, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import McpAppFrame from '@/components/chat/McpAppFrame'
import '@/i18n'
import { openMcpApp } from '@/lib/mcp'

vi.mock('@/lib/mcp', () => ({ openMcpApp: vi.fn() }))

const RESULT = { structuredContent: { case_id: 7, conflicts: [] } }

// The app inside the iframe, played by the test: it posts to the host as the iframe's window would.
function fromApp(frame: HTMLIFrameElement, data: object) {
  act(() => {
    window.dispatchEvent(new MessageEvent('message', { data: { jsonrpc: '2.0', ...data }, source: frame.contentWindow }))
  })
}

describe('McpAppFrame', () => {
  afterEach(() => vi.clearAllMocks())

  it('opens the app sandboxed, answers its handshake and sends the tool result', async () => {
    vi.mocked(openMcpApp).mockResolvedValue({ html: '<p>app</p>', result: RESULT })
    render(<McpAppFrame tool="compare_documents" argsJson='{"case_id":7}' />)

    const frame = (await screen.findByTitle(/compare_documents/)) as HTMLIFrameElement
    expect(openMcpApp).toHaveBeenCalledWith('compare_documents', { case_id: 7 })
    expect(frame.getAttribute('sandbox')).toBe('allow-scripts') // no allow-same-origin: no access to our page
    expect(frame.getAttribute('srcdoc')).toBe('<p>app</p>')

    const posted = vi.spyOn(frame.contentWindow!, 'postMessage')
    fromApp(frame, { id: 1, method: 'ui/initialize', params: {} })
    expect(posted).toHaveBeenLastCalledWith(
      expect.objectContaining({ id: 1, result: expect.objectContaining({ protocolVersion: '2026-01-26' }) }),
      '*',
    )
    fromApp(frame, { method: 'ui/notifications/initialized' })
    expect(posted).toHaveBeenCalledWith(
      { jsonrpc: '2.0', method: 'ui/notifications/tool-input', params: { arguments: { case_id: 7 } } },
      '*',
    )
    expect(posted).toHaveBeenLastCalledWith(
      { jsonrpc: '2.0', method: 'ui/notifications/tool-result', params: RESULT },
      '*',
    )

    fromApp(frame, { method: 'ui/notifications/size-changed', params: { height: 320 } })
    expect(frame.style.height).toBe('320px')
  })

  it('ignores messages from other windows', async () => {
    vi.mocked(openMcpApp).mockResolvedValue({ html: '<p>app</p>', result: RESULT })
    render(<McpAppFrame tool="compare_documents" argsJson="{}" />)
    const frame = (await screen.findByTitle(/compare_documents/)) as HTMLIFrameElement
    const posted = vi.spyOn(frame.contentWindow!, 'postMessage')
    act(() => {
      window.dispatchEvent(new MessageEvent('message', { data: { jsonrpc: '2.0', id: 1, method: 'ui/initialize' } }))
    })
    expect(posted).not.toHaveBeenCalled()
  })

  it('shows the real error when the app cannot open', async () => {
    vi.mocked(openMcpApp).mockRejectedValue(new Error('MCP tools/call: Not logged in'))
    render(<McpAppFrame tool="compare_documents" argsJson="{}" />)
    expect(await screen.findByRole('alert')).toHaveTextContent('Not logged in')
  })
})
