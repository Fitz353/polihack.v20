import { useTranslation } from 'react-i18next'

export interface SourceRef {
  document: string
  page?: number
  quote?: string
}

/** Where a value came from: document, page and the exact quote, so the notary can check it. */
export function SourceLine({ source }: { source: SourceRef }) {
  const { t } = useTranslation()
  return (
    <p className="text-muted-foreground text-sm">
      {source.document}
      {source.page !== undefined && `, ${t('a2ui.page', { page: source.page })}`}
      {source.quote && `: “${source.quote}”`}
    </p>
  )
}
