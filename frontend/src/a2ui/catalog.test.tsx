import { A2uiSurface } from '@a2ui/react'
import { MessageProcessor } from '@a2ui/web_core'
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import { CATALOG_ID, notarlyCatalog } from '@/a2ui/catalog'

function renderSurface(components: Record<string, unknown>[], dataModel: Record<string, unknown> = {}) {
  const onAction = vi.fn()
  const processor = new MessageProcessor([notarlyCatalog], onAction)
  act(() => {
    processor.processMessages([
      { version: '1.0', createSurface: { surfaceId: 's1', catalogId: CATALOG_ID } },
      { version: '1.0', updateComponents: { surfaceId: 's1', components } },
      { version: '1.0', updateDataModel: { surfaceId: 's1', path: '/', value: dataModel } },
    ])
  })
  const surface = processor.model.surfacesMap.get('s1')
  if (!surface) throw new Error('surface s1 was not created')
  render(<A2uiSurface surface={surface} />)
  return onAction
}

describe('A2UI catalog', () => {
  it('matches the contract the backend builds against', async () => {
    // Update after a change: npm run contracts
    await expect(JSON.stringify(notarlyCatalog.toJson(), null, 2) + '\n').toMatchFileSnapshot(
      '../../../contracts/a2ui-catalog.json',
    )
  })

  const approval = {
    id: 'root',
    component: 'ApprovalCard',
    summary: 'Ask the seller for a clearer ID photo.',
    args: { case_id: 14 },
    comment: { '@path': '/comment' },
    onApprove: { event: { name: 'approve', context: { call_id: 'c1' } } },
    onReject: { event: { name: 'reject', context: { call_id: 'c1', comment: { '@path': '/comment' } } } },
  }

  it('sends the approval back to the agent', async () => {
    const onAction = renderSurface([approval], { comment: '' })

    expect(screen.getByText('Needs your approval')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Approve' }))

    await waitFor(() =>
      expect(onAction).toHaveBeenCalledWith(
        expect.objectContaining({ name: 'approve', surfaceId: 's1', context: { call_id: 'c1' } }),
      ),
    )
  })

  it('sends a rejection back with the comment', async () => {
    const onAction = renderSurface([approval], { comment: '' })

    fireEvent.change(screen.getByRole('textbox', { name: 'Comment (sent back with a rejection)' }), {
      target: { value: 'Wrong buyer name' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Reject' }))

    await waitFor(() =>
      expect(onAction).toHaveBeenCalledWith(
        expect.objectContaining({ name: 'reject', context: { call_id: 'c1', comment: 'Wrong buyer name' } }),
      ),
    )
  })

  it('confirms one field with its id', async () => {
    const onAction = renderSurface([
      {
        id: 'root',
        component: 'CaseField',
        label: 'Area',
        value: '74.50 m²',
        status: 'unconfirmed',
        flag: 'conflict',
        sources: [{ document: 'Property title', page: 2, quote: '74,50 mp' }],
        onConfirm: { event: { name: 'confirm_field', context: { field_id: 3 } } },
      },
    ])

    expect(screen.getByText('Not confirmed')).toBeInTheDocument()
    expect(screen.getByText('Conflict')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Confirm' }))

    await waitFor(() =>
      expect(onAction).toHaveBeenCalledWith(expect.objectContaining({ name: 'confirm_field', context: { field_id: 3 } })),
    )
  })

  it('shows a conflict with both sources inside a stack', () => {
    renderSurface([
      { id: 'root', component: 'Stack', children: ['area'] },
      {
        id: 'area',
        component: 'ConflictComparison',
        label: 'Area',
        left: { document: 'Property title', page: 2, value: '74.50 m²' },
        right: { document: 'Land registry extract', value: '68.20 m²' },
        onPickLeft: { event: { name: 'pick_value', context: { side: 'left' } } },
        onPickRight: { event: { name: 'pick_value', context: { side: 'right' } } },
        onRequestDocument: { event: { name: 'request_document', context: {} } },
      },
    ])

    expect(screen.getByText('Area')).toBeInTheDocument()
    expect(screen.getByText('Conflict')).toBeInTheDocument()
    expect(screen.getByText('74.50 m²')).toBeInTheDocument()
    expect(screen.getByText('68.20 m²')).toBeInTheDocument()
  })

  it('writes the picked slot to the data model and sends it', async () => {
    const onAction = renderSurface([
      {
        id: 'root',
        component: 'SlotPicker',
        slots: ['2026-12-07T09:00:00Z'],
        selected: { '@path': '/slot' },
        onPick: { event: { name: 'book', context: { slot: { '@path': '/slot' } } } },
      },
    ])

    fireEvent.click(screen.getAllByRole('button')[0])
    fireEvent.click(screen.getByRole('button', { name: 'Book this time' }))

    await waitFor(() =>
      expect(onAction).toHaveBeenCalledWith(
        expect.objectContaining({ name: 'book', context: { slot: '2026-12-07T09:00:00Z' } }),
      ),
    )
  })
})
