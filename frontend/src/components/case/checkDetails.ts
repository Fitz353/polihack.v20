import type { TFunction } from 'i18next'

// The checks' `details` (backend/app/checks/rules.py) as short lines for the notary. Documents come as
// "party.doc_type" or "party.doc_type:field.key"; anything unknown is shown as sent, never dropped.

function refLabel(t: TFunction, ref: string): string {
  const [document, field] = ref.split(':')
  const [party, docType] = document.split('.')
  if (!party || !docType || !t(`docTypes.${docType}`, { defaultValue: '' })) return ref
  const label = t('workspace.findings.docRef', {
    document: t(`docTypes.${docType}`),
    party: t(`docParties.${party}`, { defaultValue: party }),
  })
  return field ? `${label}: ${t(`fieldKeys.${field}`, { defaultValue: field })}` : label
}

// Known bare words the checks send, not document refs.
const WORDS: Record<string, string> = { 'appointment date': 'workspace.findings.appointmentDate' }

function entryLabel(t: TFunction, entry: unknown): string {
  if (typeof entry === 'string') {
    if (WORDS[entry]) return t(WORDS[entry])
    // The marriage check sends bare parties ("seller"): an unanswered "married?" question.
    if (!entry.includes('.')) return t(`docParties.${entry}`, { defaultValue: entry })
    return refLabel(t, entry)
  }
  if (entry && typeof entry === 'object' && 'doc_type' in entry && 'party' in entry) {
    return refLabel(t, `${String(entry.party)}.${String(entry.doc_type)}`)
  }
  return JSON.stringify(entry)
}

function list(value: unknown): unknown[] {
  return Array.isArray(value) ? value : []
}

function dateLabel(iso: string, language: string): string {
  const date = new Date(`${iso}T00:00:00`)
  return Number.isNaN(date.getTime())
    ? iso
    : new Intl.DateTimeFormat(language, { day: 'numeric', month: 'short', year: 'numeric' }).format(date)
}

export function checkDetailLines(t: TFunction, details: Record<string, unknown>, language: string): string[] {
  const lines: string[] = []
  const values = details.values
  if (values && typeof values === 'object' && Object.keys(values).length > 0) {
    const read = Object.entries(values as Record<string, unknown>).map(([ref, value]) => `${refLabel(t, ref)}: ${String(value)}`)
    lines.push(t('workspace.findings.read', { list: read.join(' · ') }))
  }
  const missing = list(details.missing)
  if (missing.length) lines.push(t('workspace.findings.missing', { list: missing.map((m) => entryLabel(t, m)).join(', ') }))
  const unanswered = list(details.unanswered)
  if (unanswered.length) {
    lines.push(t('workspace.findings.unanswered', { list: unanswered.map((u) => entryLabel(t, u)).join(', ') }))
  }
  const unreadable = list(details.unreadable)
  if (unreadable.length) {
    lines.push(t('workspace.findings.unreadable', { list: unreadable.map((u) => entryLabel(t, u)).join(', ') }))
  }
  for (const item of list(details.expired)) {
    if (item && typeof item === 'object' && 'document' in item && 'valid_until' in item) {
      lines.push(t('workspace.findings.expired', { document: refLabel(t, String(item.document)), date: dateLabel(String(item.valid_until), language) }))
    }
  }
  const married = list(details.married)
  if (married.length) {
    lines.push(t('workspace.findings.married', { list: married.map((p) => t(`docParties.${String(p)}`, { defaultValue: String(p) })).join(', ') }))
  }
  if (typeof details.on_extract === 'string') lines.push(t('workspace.findings.onExtract', { value: details.on_extract }))
  if (details.declared === true) lines.push(t('workspace.findings.declared'))
  return lines
}
