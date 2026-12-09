import type { QueryClient } from '@tanstack/react-query'
import { createRootRouteWithContext, Outlet, redirect, useLocation } from '@tanstack/react-router'
import { lazy, Suspense } from 'react'
import { AppLayout } from '@/components/app-layout'
import { loadCurrentUser } from '@/auth/session'
import { isStaffOnlyPath } from '@/components/nav'
import { useDocumentStatusStream } from '@/documents/status-stream'

const Devtools = import.meta.env.DEV ? lazy(() => import('@/components/devtools')) : () => null

export const LOGIN_PATH = '/login'

export const Route = createRootRouteWithContext<{ queryClient: QueryClient }>()({
  beforeLoad: async ({ context, location }) => {
    const user = await loadCurrentUser(context.queryClient)
    const onLogin = location.pathname === LOGIN_PATH
    if (!user && !onLogin) {
      // eslint-disable-next-line @typescript-eslint/only-throw-error -- router redirect API
      throw redirect({ to: LOGIN_PATH, search: { redirect: location.href } })
    }
    if (user && (onLogin || (user.role === 'demo' && isStaffOnlyPath(location.pathname)))) {
      // eslint-disable-next-line @typescript-eslint/only-throw-error -- router redirect API
      throw redirect({ to: '/' })
    }
  },
  component: RootComponent,
})

function RootComponent() {
  const { pathname } = useLocation()
  return (
    <>
      {pathname === LOGIN_PATH ? <Outlet /> : <AuthenticatedApp />}
      <Suspense>
        <Devtools />
      </Suspense>
    </>
  )
}

function AuthenticatedApp() {
  useDocumentStatusStream()
  return (
    <AppLayout>
      <Outlet />
    </AppLayout>
  )
}
