import { useTranslation } from 'react-i18next'
import { ExternalLink } from 'lucide-react'

export interface SourceRef {
  document: string
  documentId?: number
  page?: number
  quote?: string
}

/** Where a value came from: document, page and the exact quote, so the notary can check it, and a link to it.
 * The agent sends the document type as its name; the page shows it in the reader's language. */
export function SourceLine({ source }: { source: SourceRef }) {
  const { t } = useTranslation()
  return (
    <p className="text-xs text-muted-foreground">
      {t(`docTypes.${source.document}`, { defaultValue: source.document })}
      {source.page !== undefined && `, ${t('a2ui.page', { page: source.page })}`}
      {source.quote && `: “${source.quote}”`}
      {source.documentId !== undefined && (
        <a
          href={`/api/documents/${source.documentId}/file`}
          target="_blank"
          rel="noreferrer"
          className="ml-1.5 inline-flex items-center gap-0.5 font-medium text-foreground/80 underline-offset-2 hover:underline"
        >
          {t('a2ui.open')}
          <ExternalLink className="size-3" aria-hidden />
        </a>
      )}
    </p>
  )
}
