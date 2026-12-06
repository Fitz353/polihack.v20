import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Navigate, useNavigate } from 'react-router'
import { House, KeyRound, Loader2, Scale, type LucideIcon } from 'lucide-react'

import logo from '@/assets/notarly-logo.png'
import LanguageToggle from '@/components/LanguageToggle'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { ApiError, type Role } from '@/lib/api'
import { homeFor, useSession } from '@/lib/session'

// Demo role picker (docs/product.md 5): signs in as one of the seeded users from backend/app/seed.py.
const DEMO_ROLES: { role: Role; icon: LucideIcon }[] = [
  { role: 'notary', icon: Scale },
  { role: 'seller', icon: House },
  { role: 'buyer', icon: KeyRound },
]

type Pending = { kind: 'form' } | { kind: 'role'; role: Role } | null

export default function LoginPage() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const session = useSession()
  const [username, setUsername] = useState('')
  const [pending, setPending] = useState<Pending>(null)
  const [error, setError] = useState<string | null>(null)

  function describe(err: unknown): string {
    if (err instanceof ApiError) {
      if (err.status === 501) return t('login.error.notBuilt', { detail: err.message })
      if (err.status === 401 || err.status === 404) return t('login.error.unknownUser')
      return t('login.error.generic', { detail: err.message })
    }
    return t('login.error.generic', { detail: err instanceof Error ? err.message : String(err) })
  }

  async function signIn(name: string, next: Exclude<Pending, null>) {
    setPending(next)
    setError(null)
    try {
      const user = await session.signIn(name)
      navigate(homeFor(user.role), { replace: true })
    } catch (err) {
      setError(describe(err))
      setPending(null)
    }
  }

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const name = username.trim()
    if (!name) {
      setError(t('login.error.required'))
      return
    }
    void signIn(name, { kind: 'form' })
  }

  const busy = pending !== null
  if (session.status === 'signedIn' && !busy) return <Navigate to={homeFor(session.user.role)} replace />

  return (
    <main className="relative flex min-h-svh flex-col items-center bg-background px-4 py-8 text-foreground">
      <div className="absolute top-4 right-4">
        <LanguageToggle />
      </div>
      <img src={logo} alt={t('app.name')} className="mt-8 mb-6 h-auto w-64 max-w-full mix-blend-lighten sm:w-80" />

      <Card className="w-full max-w-sm gap-6 py-6 [--card-spacing:--spacing(6)]">
        <CardHeader>
          <CardTitle className="text-3xl font-normal">{t('login.title')}</CardTitle>
        </CardHeader>

        <CardContent className="flex flex-col gap-6">
          <form noValidate onSubmit={onSubmit} className="flex flex-col gap-4">
            <div className="flex flex-col gap-2">
              <Label htmlFor="username" className="font-semibold">
                {t('login.username')}
              </Label>
              <Input
                id="username"
                name="username"
                autoComplete="username"
                autoFocus
                value={username}
                onChange={(event) => setUsername(event.target.value)}
                aria-invalid={error ? true : undefined}
                aria-describedby={error ? 'login-error' : undefined}
                disabled={busy}
                className="h-10"
              />
              {error && (
                <p id="login-error" role="alert" className="text-sm text-destructive">
                  {error}
                </p>
              )}
            </div>
            <Button type="submit" size="lg" disabled={busy} className="h-10 w-full rounded-full">
              {pending?.kind === 'form' && <Loader2 className="animate-spin" aria-hidden />}
              {t('login.continue')}
            </Button>
          </form>

          <div className="flex flex-col gap-3 border-t pt-5">
            <p className="text-sm font-semibold">{t('login.demo.title')}</p>
            <div className="grid grid-cols-3 gap-2">
              {DEMO_ROLES.map(({ role, icon: Icon }) => (
                <Button
                  key={role}
                  type="button"
                  variant="secondary"
                  disabled={busy}
                  onClick={() => void signIn(role, { kind: 'role', role })}
                  className="h-auto flex-col gap-1 py-3"
                >
                  {pending?.kind === 'role' && pending.role === role ? (
                    <Loader2 className="size-5 animate-spin" aria-hidden />
                  ) : (
                    <Icon className="size-5" aria-hidden />
                  )}
                  {t(`login.demo.${role}`)}
                </Button>
              ))}
            </div>
          </div>
        </CardContent>
      </Card>
    </main>
  )
}
