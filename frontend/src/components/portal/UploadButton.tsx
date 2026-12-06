import { useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Upload } from 'lucide-react'

import { Button } from '@/components/ui/button'
import { uploadDocument, type CaseDocument, type DocParty, type DocType } from '@/lib/api'
import { outlineOnCard } from '@/lib/pill'

// Picks a file and uploads it as this document type and side in one step; reports the real error.
export default function UploadButton({
  caseId,
  docType,
  party,
  label,
  text = label,
  primary = false,
  onUploaded,
}: {
  caseId: number
  docType: DocType
  party: DocParty
  label: string
  /** Shorter visible text, when the row already names the document; `label` stays the accessible name. */
  text?: string
  primary?: boolean
  onUploaded: (document: CaseDocument) => Promise<void>
}) {
  const { t } = useTranslation()
  const input = useRef<HTMLInputElement>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function upload(file: File | undefined) {
    if (!file) return
    setBusy(true)
    setError(null)
    try {
      const document = await uploadDocument(caseId, docType, party, file)
      await onUploaded(document)
    } catch (err) {
      setError(t('workspace.upload.error', { detail: err instanceof Error ? err.message : String(err) }))
    } finally {
      setBusy(false)
      if (input.current) input.current.value = ''
    }
  }

  return (
    <div className="flex flex-col items-end gap-1">
      <input
        ref={input}
        type="file"
        className="sr-only"
        accept="application/pdf,image/jpeg,image/png"
        aria-label={label}
        tabIndex={-1}
        onChange={(event) => void upload(event.target.files?.[0])}
      />
      <Button
        size="sm"
        variant={primary ? 'default' : 'outline'}
        className={primary ? undefined : outlineOnCard}
        disabled={busy}
        aria-label={text === label ? undefined : label}
        onClick={() => input.current?.click()}
      >
        <Upload aria-hidden />
        {busy ? t('workspace.upload.busy') : text}
      </Button>
      {error && (
        <p role="alert" className="text-xs text-destructive">
          {error}
        </p>
      )}
    </div>
  )
}
