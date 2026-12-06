import { useTranslation } from 'react-i18next'

import { Badge } from '@/components/ui/badge'
import type { CaseStatus } from '@/lib/api'

const VARIANT = { open: 'secondary', approved: 'default', cancelled: 'outline' } as const

export default function CaseStatusBadge({ status, onNavy = false }: { status: CaseStatus; onNavy?: boolean }) {
  const { t } = useTranslation()
  const outlineColour = onNavy ? 'text-foreground' : 'text-card-foreground'
  return (
    <Badge variant={VARIANT[status]} className={status === 'cancelled' ? outlineColour : undefined}>
      {t(`dashboard.upcoming.status.${status}`)}
    </Badge>
  )
}
