import { useQueryClient } from '@tanstack/react-query'
import { useNavigate } from '@tanstack/react-router'
import { type SubmitEvent, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useLogin } from '@/api/generated/identity/identity'
import { currentUserKey, isUnauthorized, safeRedirect } from '@/auth/session'
import { LanguageSwitcher } from '@/components/language-switcher'
import { ThemeToggle } from '@/components/theme-toggle'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'

export function LoginPage({ redirectTo }: { redirectTo?: string }) {
  const { t } = useTranslation()
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const login = useLogin({
    mutation: {
      onSuccess: async (response) => {
        if (response.status !== 200) return
        queryClient.setQueryData(currentUserKey, response.data)
        await navigate({ href: safeRedirect(redirectTo), replace: true })
      },
    },
  })

  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    login.mutate({ data: { email, password } })
  }

  const error = login.isError
    ? isUnauthorized(login.error)
      ? t('login.wrongCredentials')
      : t('login.failed')
    : null

  return (
    <main className="flex min-h-svh flex-col items-center justify-center gap-6 p-4">
      <form
        onSubmit={submit}
        className="flex w-full max-w-sm flex-col gap-4 rounded-xl border bg-card p-6 shadow-sm"
      >
        <header className="flex flex-col gap-1">
          <h1 className="text-2xl font-semibold">{t('app.name')}</h1>
          <p className="text-sm text-muted-foreground">{t('login.subtitle')}</p>
        </header>
        <div className="flex flex-col gap-2">
          <Label htmlFor="email">{t('login.email')}</Label>
          <Input
            id="email"
            type="email"
            autoComplete="username"
            required
            autoFocus
            value={email}
            onChange={(e) => {
              setEmail(e.target.value)
            }}
          />
        </div>
        <div className="flex flex-col gap-2">
          <Label htmlFor="password">{t('login.password')}</Label>
          <Input
            id="password"
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(e) => {
              setPassword(e.target.value)
            }}
          />
        </div>
        {error && (
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
        )}
        <Button type="submit" size="lg" disabled={login.isPending}>
          {login.isPending ? t('login.submitting') : t('login.submit')}
        </Button>
      </form>
      <div className="flex items-center gap-1">
        <ThemeToggle />
        <LanguageSwitcher />
      </div>
    </main>
  )
}
