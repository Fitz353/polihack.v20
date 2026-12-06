import { useTranslation } from 'react-i18next'
import { RotateCw } from 'lucide-react'

import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { outlineOnCard } from '@/lib/pill'

// A first load that failed: the real error and a way to try again (CLAUDE.md rule 6).
export default function LoadError({ title, error, onRetry }: { title: string; error: string; onRetry: () => void }) {
  const { t } = useTranslation()
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        <CardDescription role="alert" className="text-destructive">
          {error}
        </CardDescription>
      </CardHeader>
      <CardContent>
        <Button variant="outline" className={outlineOnCard} onClick={onRetry}>
          <RotateCw aria-hidden />
          {t('dashboard.retry')}
        </Button>
      </CardContent>
    </Card>
  )
}
