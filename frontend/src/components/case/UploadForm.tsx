import { useRef, useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Upload } from 'lucide-react'

import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { NativeSelect, NativeSelectOption } from '@/components/ui/native-select'
import { uploadDocument, type DocParty, type DocType } from '@/lib/api'

const DOC_TYPES: DocType[] = [
  'id_card',
  'property_title',
  'land_registry_extract',
  'fiscal_certificate',
  'energy_certificate',
  'marriage_certificate',
  'owners_association_certificate',
  'utility_bill',
  'spouse_consent',
  'bank_consent',
]
const PARTIES: DocParty[] = ['office', 'seller', 'buyer', 'seller_spouse', 'buyer_spouse']

// The notary uploads for any side (the office pulls the land registry extract itself). PDF, JPEG or PNG, up to 10 MB.
export default function UploadForm({ caseId, onUploaded }: { caseId: number; onUploaded: () => Promise<void> }) {
  const { t } = useTranslation()
  const [docType, setDocType] = useState<DocType>('land_registry_extract')
  const [party, setParty] = useState<DocParty>('office')
  const [file, setFile] = useState<File | null>(null)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState<{ kind: 'ok' | 'error'; text: string } | null>(null)
  const fileInput = useRef<HTMLInputElement>(null)

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (!file) {
      setMessage({ kind: 'error', text: t('workspace.upload.noFile') })
      return
    }
    setBusy(true)
    setMessage(null)
    try {
      const document = await uploadDocument(caseId, docType, party, file)
      setMessage({ kind: 'ok', text: t('workspace.upload.done', { version: document.version }) })
      setFile(null)
      if (fileInput.current) fileInput.current.value = ''
      await onUploaded()
    } catch (err) {
      setMessage({
        kind: 'error',
        text: t('workspace.upload.error', { detail: err instanceof Error ? err.message : String(err) }),
      })
    } finally {
      setBusy(false)
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg">{t('workspace.upload.title')}</CardTitle>
        <CardDescription>{t('workspace.upload.description')}</CardDescription>
      </CardHeader>
      <CardContent>
        <form className="grid gap-4 sm:grid-cols-2" onSubmit={(event) => void submit(event)}>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="upload-type">{t('workspace.upload.type')}</Label>
            <NativeSelect
              id="upload-type"
              className="w-full"
              value={docType}
              onChange={(event) => setDocType(event.target.value as DocType)}
            >
              {DOC_TYPES.map((type) => (
                <NativeSelectOption key={type} value={type}>
                  {t(`docTypes.${type}`)}
                </NativeSelectOption>
              ))}
            </NativeSelect>
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="upload-party">{t('workspace.upload.party')}</Label>
            <NativeSelect
              id="upload-party"
              className="w-full"
              value={party}
              onChange={(event) => setParty(event.target.value as DocParty)}
            >
              {PARTIES.map((side) => (
                <NativeSelectOption key={side} value={side}>
                  {t(`docParties.${side}`)}
                </NativeSelectOption>
              ))}
            </NativeSelect>
          </div>
          <div className="flex flex-col gap-1.5 sm:col-span-2">
            <Label htmlFor="upload-file">{t('workspace.upload.file')}</Label>
            <Input
              id="upload-file"
              ref={fileInput}
              type="file"
              accept="application/pdf,image/jpeg,image/png"
              onChange={(event) => setFile(event.target.files?.[0] ?? null)}
            />
          </div>
          <div className="flex flex-wrap items-center gap-3 sm:col-span-2">
            <Button type="submit" disabled={busy}>
              <Upload aria-hidden />
              {busy ? t('workspace.upload.busy') : t('workspace.upload.submit')}
            </Button>
            {message && (
              <p
                role={message.kind === 'error' ? 'alert' : 'status'}
                className={message.kind === 'error' ? 'text-sm text-destructive' : 'text-sm text-muted-foreground'}
              >
                {message.text}
              </p>
            )}
          </div>
        </form>
      </CardContent>
    </Card>
  )
}
