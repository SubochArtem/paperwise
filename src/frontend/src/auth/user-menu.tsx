import { useQueryClient } from '@tanstack/react-query'
import { useRouter } from '@tanstack/react-router'
import { LogOut } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { useLogout } from '@/api/generated/identity/identity'
import { clearSession, useCurrentUser } from '@/auth/session'
import { Button } from '@/components/ui/button'

export function UserMenu() {
  const { t } = useTranslation()
  const user = useCurrentUser()
  const queryClient = useQueryClient()
  const router = useRouter()
  const logout = useLogout({
    mutation: {
      onSuccess: async () => {
        clearSession(queryClient)
        await router.invalidate()
      },
    },
  })

  if (!user) return null
  return (
    <div className="flex items-center justify-between gap-2">
      <span className="truncate text-sm" title={user.email}>
        {user.email}
      </span>
      <Button
        variant="ghost"
        size="icon-xs"
        aria-label={t('login.logout')}
        title={t('login.logout')}
        disabled={logout.isPending}
        onClick={() => {
          logout.mutate()
        }}
      >
        <LogOut />
      </Button>
    </div>
  )
}
