import { Link } from '@tanstack/react-router'
import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { useCurrentUser } from '@/auth/session'
import { UserMenu } from '@/auth/user-menu'
import { ApiStatus } from '@/components/api-status'
import { LanguageSwitcher } from '@/components/language-switcher'
import { navItems } from '@/components/nav'
import { ThemeToggle } from '@/components/theme-toggle'

export function AppLayout({ children }: { children: ReactNode }) {
  const { t } = useTranslation()
  const isDemo = useCurrentUser()?.role === 'demo'
  const items = isDemo ? navItems.filter((item) => !item.staffOnly) : navItems
  return (
    <div className="flex min-h-svh">
      <aside className="flex w-56 shrink-0 flex-col border-r bg-sidebar text-sidebar-foreground">
        <div className="px-4 py-5 text-lg font-semibold">{t('app.name')}</div>
        <nav className="flex flex-1 flex-col gap-1 px-2">
          {items.map(({ to, page, icon: Icon }) => (
            <Link
              key={to}
              to={to}
              activeOptions={{ exact: to === '/' }}
              className="flex items-center gap-2 rounded-md px-3 py-2 text-sm hover:bg-sidebar-accent data-[status=active]:bg-sidebar-accent data-[status=active]:font-medium"
            >
              <Icon className="size-4" />
              {t(`nav.${page}`)}
            </Link>
          ))}
        </nav>
        <div className="flex flex-col gap-3 p-4">
          <UserMenu />
          <ApiStatus />
          <div className="flex items-center gap-1">
            <ThemeToggle />
            <LanguageSwitcher />
          </div>
        </div>
      </aside>
      <main className="flex-1 p-8">{children}</main>
    </div>
  )
}
