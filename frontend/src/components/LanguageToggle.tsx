import { useTranslation } from 'react-i18next'

import { LANGUAGES } from '@/i18n'
import { pillItem, pillTrack } from '@/lib/pill'
import { setLanguage } from '@/lib/preferences'

export default function LanguageToggle() {
  const { t, i18n } = useTranslation()
  return (
    <div role="group" aria-label={t('shell.language')} className={pillTrack}>
      {LANGUAGES.map((language) => (
        <button
          key={language}
          type="button"
          aria-pressed={i18n.language === language}
          onClick={() => setLanguage(language)}
          className={pillItem(i18n.language === language, 'px-2.5 text-xs uppercase')}
        >
          {language}
        </button>
      ))}
    </div>
  )
}
