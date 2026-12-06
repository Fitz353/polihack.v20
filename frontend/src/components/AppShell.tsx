import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { NavLink, Outlet, useNavigate } from 'react-router'
import { Bot, LogOut, Menu, Paperclip, UserRound } from 'lucide-react'

import logo from '@/assets/notarly-logo.png'
import AssistantChatPanel from '@/components/assistant/AssistantChatPanel'
import OfficeChatPanel from '@/components/chat/OfficeChatPanel'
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
import { demoUsers, type Role, type User } from '@/lib/api'
import { pillItem, pillTrack } from '@/lib/pill'
import { setLanguage } from '@/lib/preferences'
import { homeFor, useSession } from '@/lib/session'

const TABS: Record<Role, { to: string; label: string }[]> = {
  notary: [
    { to: '/dashboard', label: 'shell.nav.dashboard' },
    { to: '/cases', label: 'shell.nav.cases' },
    { to: '/capabilities', label: 'shell.nav.capabilities' },
  ],
  seller: [{ to: '/portal', label: 'shell.nav.portal' }],
  buyer: [{ to: '/portal', label: 'shell.nav.portal' }],
}

const CHAT_OPEN = 'notarly.chatOpen'

export default function AppShell() {
  const { t, i18n } = useTranslation()
  const navigate = useNavigate()
  const session = useSession()
  const [switching, setSwitching] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  // Demo role switcher (docs/product.md 7): the seeded users from the server; it signs in as the one picked,
  // so permissions stay real.
  const [users, setUsers] = useState<User[]>([])
  // The chat, docked beside every page: the notary's office agent, or a client's own assistant. Stays open across
  // pages and reloads.
  const [chatOpen, setChatOpen] = useState(() => localStorage.getItem(CHAT_OPEN) === 'true')

  function toggleChat(open: boolean) {
    localStorage.setItem(CHAT_OPEN, String(open))
    setChatOpen(open)
  }

  useEffect(() => {
    let active = true
    demoUsers()
      .then((list) => active && setUsers(list))
      .catch((err: unknown) => {
        if (active) setError(t('shell.usersError', { detail: err instanceof Error ? err.message : String(err) }))
      })
    return () => {
      active = false
    }
  }, [t])

  if (session.status !== 'signedIn') return null
  const { user } = session

  async function viewAs(username: string) {
    if (username === user.username) return
    setSwitching(username)
    setError(null)
    try {
      const next = await session.signIn(username)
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
    <div className="flex min-h-svh">
      <div className="flex min-w-0 flex-1 flex-col">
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
              <Button
                variant="ghost"
                aria-pressed={chatOpen}
                onClick={() => toggleChat(!chatOpen)}
                className="h-9 rounded-full text-sidebar-foreground hover:bg-sidebar-accent hover:text-sidebar-foreground aria-pressed:bg-sidebar-accent"
              >
                {user.role === 'notary' ? <Bot aria-hidden /> : <Paperclip aria-hidden />}
                <span className="hidden sm:inline">{t(user.role === 'notary' ? 'chat.open' : 'assistant.open')}</span>
              </Button>
              <div className="hidden items-center gap-2 lg:flex">
                <span className="text-xs text-sidebar-foreground/70">{t('shell.viewAs')}</span>
                <div role="group" aria-label={t('shell.viewAs')} className={pillTrack}>
                  {users.map((demo) => (
                    <button
                      key={demo.username}
                      type="button"
                      aria-pressed={demo.username === user.username}
                      disabled={switching !== null}
                      onClick={() => void viewAs(demo.username)}
                      className={pillItem(demo.username === user.username, 'text-xs')}
                    >
                      {t(`login.demo.${demo.role}`)}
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
                    <DropdownMenuRadioGroup value={user.username} onValueChange={(username) => void viewAs(username)}>
                      {users.map((demo) => (
                        <DropdownMenuRadioItem key={demo.username} value={demo.username}>
                          {t(`login.demo.${demo.role}`)}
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
      {chatOpen &&
        (user.role === 'notary' ? (
          <OfficeChatPanel key={user.id} userId={user.id} onClose={() => toggleChat(false)} />
        ) : (
          <AssistantChatPanel key={user.id} userId={user.id} role={user.role} onClose={() => toggleChat(false)} />
        ))}
    </div>
  )
}
