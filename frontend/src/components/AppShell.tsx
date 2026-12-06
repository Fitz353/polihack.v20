import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { NavLink, Outlet, useNavigate } from 'react-router'
import { LogOut, Menu, UserRound } from 'lucide-react'

import logo from '@/assets/notarly-logo.png'
import LanguageToggle from '@/components/LanguageToggle'
import ThemeToggle from '@/components/ThemeToggle'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { LANGUAGES } from '@/i18n'
import type { Role } from '@/lib/api'
import { pillItem, pillTrack } from '@/lib/pill'
import { setLanguage } from '@/lib/preferences'
import { homeFor, useSession } from '@/lib/session'

const TABS: Record<Role, { to: string; label: string }[]> = {
  notary: [
    { to: '/dashboard', label: 'shell.nav.dashboard' },
    { to: '/cases', label: 'shell.nav.cases' },
  ],
  seller: [{ to: '/portal', label: 'shell.nav.portal' }],
  buyer: [{ to: '/portal', label: 'shell.nav.portal' }],
}

// Demo role switcher (docs/product.md 7): signs in as another seeded user, so permissions stay real.
const ROLES: Role[] = ['notary', 'seller', 'buyer']

export default function AppShell() {
  const { t, i18n } = useTranslation()
  const navigate = useNavigate()
  const session = useSession()
  const [switching, setSwitching] = useState<Role | null>(null)
  const [error, setError] = useState<string | null>(null)

  if (session.status !== 'signedIn') return null
  const { user } = session

  async function viewAs(role: Role) {
    if (role === user.role) return
    setSwitching(role)
    setError(null)
    try {
      const next = await session.signIn(role)
      navigate(homeFor(next.role))
    } catch (err) {
      setError(t('shell.switchError', { detail: err instanceof Error ? err.message : String(err) }))
    } finally {
      setSwitching(null)
    }
  }

  async function signOut() {
    setError(null)
    try {
      await session.signOut()
      navigate('/login')
    } catch (err) {
      setError(t('shell.logoutError', { detail: err instanceof Error ? err.message : String(err) }))
    }
  }

  return (
    <div className="flex min-h-svh flex-col">
      <header className="border-b border-sidebar-border bg-sidebar text-sidebar-foreground">
        <div className="flex h-16 items-center gap-4 px-4 lg:px-6">
          <img src={logo} alt={t('app.name')} className="h-12 w-auto mix-blend-lighten" />

          <nav aria-label={t('shell.nav.label')} className={`${pillTrack} hidden lg:flex`}>
            {TABS[user.role].map((tab) => (
              <NavLink key={tab.to} to={tab.to} className={({ isActive }) => pillItem(isActive, 'px-4')}>
                {t(tab.label)}
              </NavLink>
            ))}
          </nav>

          <div className="ml-auto flex items-center gap-3">
            <div className="hidden items-center gap-2 lg:flex">
              <span className="text-xs text-sidebar-foreground/70">{t('shell.viewAs')}</span>
              <div role="group" aria-label={t('shell.viewAs')} className={pillTrack}>
                {ROLES.map((role) => (
                  <button
                    key={role}
                    type="button"
                    aria-pressed={role === user.role}
                    disabled={switching !== null}
                    onClick={() => void viewAs(role)}
                    className={pillItem(role === user.role, 'text-xs')}
                  >
                    {t(`login.demo.${role}`)}
                  </button>
                ))}
              </div>
            </div>
            <div className="hidden lg:block">
              <LanguageToggle />
            </div>
            <ThemeToggle />

            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button
                  variant="ghost"
                  aria-label={t('shell.menu')}
                  className="h-9 rounded-full text-sidebar-foreground hover:bg-sidebar-accent hover:text-sidebar-foreground"
                >
                  <Menu className="lg:hidden" aria-hidden />
                  <UserRound className="hidden lg:block" aria-hidden />
                  <span className="hidden lg:inline">{user.display_name}</span>
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-56">
                <DropdownMenuLabel>
                  <span className="block text-sm text-foreground">{user.display_name}</span>
                  <span className="block text-xs font-normal">{t(`login.demo.${user.role}`)}</span>
                </DropdownMenuLabel>

                <div className="lg:hidden">
                  <DropdownMenuSeparator />
                  {TABS[user.role].map((tab) => (
                    <DropdownMenuItem key={tab.to} onSelect={() => navigate(tab.to)}>
                      {t(tab.label)}
                    </DropdownMenuItem>
                  ))}
                  <DropdownMenuSeparator />
                  <DropdownMenuLabel>{t('shell.viewAs')}</DropdownMenuLabel>
                  <DropdownMenuRadioGroup value={user.role} onValueChange={(role) => void viewAs(role as Role)}>
                    {ROLES.map((role) => (
                      <DropdownMenuRadioItem key={role} value={role}>
                        {t(`login.demo.${role}`)}
                      </DropdownMenuRadioItem>
                    ))}
                  </DropdownMenuRadioGroup>
                  <DropdownMenuSeparator />
                  <DropdownMenuLabel>{t('shell.language')}</DropdownMenuLabel>
                  <DropdownMenuRadioGroup
                    value={i18n.language}
                    onValueChange={(language) => setLanguage(language as (typeof LANGUAGES)[number])}
                  >
                    {LANGUAGES.map((language) => (
                      <DropdownMenuRadioItem key={language} value={language} className="uppercase">
                        {language}
                      </DropdownMenuRadioItem>
                    ))}
                  </DropdownMenuRadioGroup>
                </div>

                <DropdownMenuSeparator />
                <DropdownMenuItem onSelect={() => void signOut()}>
                  <LogOut aria-hidden />
                  {t('shell.logout')}
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </div>
        {error && (
          <p role="alert" className="border-t border-sidebar-border px-4 py-2 text-sm text-destructive lg:px-6">
            {error}
          </p>
        )}
      </header>

      <main className="flex-1 px-4 py-6 lg:px-6">
        <Outlet />
      </main>
    </div>
  )
}
