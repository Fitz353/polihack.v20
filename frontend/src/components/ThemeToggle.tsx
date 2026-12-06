import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Moon, Sun } from 'lucide-react'

import { Button } from '@/components/ui/button'
import { isDark, setDark } from '@/lib/preferences'

export default function ThemeToggle() {
  const { t } = useTranslation()
  const [dark, setDarkState] = useState(isDark)

  function toggle() {
    setDark(!dark)
    setDarkState(!dark)
  }

  return (
    <Button
      type="button"
      variant="ghost"
      size="icon"
      onClick={toggle}
      aria-label={dark ? t('shell.theme.light') : t('shell.theme.dark')}
      className="rounded-full text-sidebar-foreground hover:bg-sidebar-accent hover:text-sidebar-foreground"
    >
      {dark ? <Sun aria-hidden /> : <Moon aria-hidden />}
    </Button>
  )
}
