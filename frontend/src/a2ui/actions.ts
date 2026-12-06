import type { TFunction } from 'i18next'

import type { ActionHandler } from '@/a2ui/useSurfaces'
import { confirmCleanFields, confirmField } from '@/lib/api'

// The notary's own decisions on a surface never go through the model: the chat calls the same endpoint as the
// Case form tab, as the logged-in notary (docs/decisions.md, the transport rule). Asking for a document again is
// the agent's work, so that one becomes a message to it, and its request waits for approval as usual.
export function officeActions(t: TFunction, askAgent: (text: string) => Promise<void>): ActionHandler {
  return async ({ name, context }) => {
    switch (name) {
      case 'confirm_field': {
        const field = await confirmField(Number(context.field_id))
        return t('a2ui.result.confirmed', { value: field.value })
      }
      case 'pick_value': {
        const field = await confirmField(Number(context.field_id), String(context.value))
        return t('a2ui.result.confirmed', { value: field.value })
      }
      case 'confirm_clean_fields': {
        const count = await confirmCleanFields(Number(context.case_id))
        return t('workspace.form.cleanDone', { count })
      }
      case 'request_document': {
        const document = t(`docTypes.${String(context.ref)}`, { defaultValue: String(context.ref) })
        await askAgent(t('a2ui.result.askAgain', { document }))
        return t('a2ui.result.asked')
      }
      default:
        throw new Error(t('a2ui.result.unknown', { name }))
    }
  }
}
