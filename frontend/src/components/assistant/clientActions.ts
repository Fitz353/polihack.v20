import type { TFunction } from 'i18next'

import type { ActionHandler } from '@/a2ui/useSurfaces'
import { answerRequest, uploadDocument, type DocParty, type DocType } from '@/lib/api'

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

// The client's own clicks on what their assistant showed: the upload goes to the same endpoints as the portal's
// upload button, as the logged-in client, never through the model (docs/decisions.md, the transport rule).
export function clientActions(t: TFunction, party: DocParty, onDone: () => void): ActionHandler {
  return async ({ name, context }) => {
    if (name !== 'upload') throw new Error(t('a2ui.result.unknown', { name }))
    const file = await pickFile()
    if (!file) return t('assistant.upload.cancelled')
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
