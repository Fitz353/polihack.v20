import { useTranslation } from 'react-i18next'

import { Card, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'

// An honest empty page for a screen that is not built yet: it says what will be here.
export default function ComingSoonPage({ page }: { page: 'dashboard' | 'cases' | 'portal' }) {
  const { t } = useTranslation()
  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-4">
      <h1 className="text-2xl font-semibold">{t(`pages.${page}.title`)}</h1>
      <Card>
        <CardHeader>
          <CardTitle>{t('pages.notBuilt')}</CardTitle>
          <CardDescription>{t(`pages.${page}.body`)}</CardDescription>
        </CardHeader>
      </Card>
    </div>
  )
}
