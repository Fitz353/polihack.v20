import type { TFunction } from 'i18next'

import type { ActionHandler } from '@/a2ui/useSurfaces'
import { answerRequest, createBooking, uploadDocument, type DocType, type PartyRole, type PropertyType } from '@/lib/api'
import { formatAppointment } from '@/lib/format'

// Opens the browser's file picker; resolves with the file, or null when the client closes it without one.
export function pickFile(): Promise<File | null> {
  return new Promise((resolve) => {
    const input = document.createElement('input')
    input.type = 'file'
    input.accept = 'application/pdf,image/*'
    input.addEventListener('change', () => resolve(input.files?.[0] ?? null))
    input.addEventListener('cancel', () => resolve(null))
    input.click()
  })
}

// The client's own clicks on what their assistant showed go to the same endpoints as the portal's upload button and
// booking page, as the logged-in client, never through the model (docs/decisions.md, the transport rule).
export function clientActions(t: TFunction, party: PartyRole, language: string, onDone: () => void): ActionHandler {
  return async ({ name, context }) => {
    if (name === 'book') {
      const slot = String(context.slot ?? '')
      if (!slot) throw new Error(t('assistant.book.pickFirst'))
      const booking = await createBooking({
        party_role: party,
        property_type: String(context.property_type) as PropertyType,
        slot_start: slot,
        answers: {},
      })
      onDone()
      return t('assistant.book.sent', { when: formatAppointment(booking.slot_start, language) })
    }
    if (name !== 'upload') throw new Error(t('a2ui.result.unknown', { name }))
    const file = await pickFile()
    if (!file) throw new Error(t('assistant.upload.cancelled')) // not done: the card stays clickable
    const uploaded = await uploadDocument(Number(context.case_id), String(context.doc_type) as DocType, party, file)
    try {
      await answerRequest(Number(context.request_id), { answer_text: null, answer_document_id: uploaded.id })
    } catch (err) {
      const detail = err instanceof Error ? err.message : String(err)
      throw new Error(t('portal.messages.uploadedNotSent', { detail }), { cause: err })
    }
    onDone()
    return t('assistant.upload.sent', { name: file.name })
  }
}
