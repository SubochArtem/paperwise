import type { QueryClient } from '@tanstack/react-query'
import { createRootRouteWithContext, Outlet } from '@tanstack/react-router'
import { lazy, Suspense } from 'react'
import { AppLayout } from '@/components/app-layout'
import { useDocumentStatusStream } from '@/documents/status-stream'

const Devtools = import.meta.env.DEV ? lazy(() => import('@/components/devtools')) : () => null

export const Route = createRootRouteWithContext<{ queryClient: QueryClient }>()({
  component: RootComponent,
})

function RootComponent() {
  useDocumentStatusStream()
  return (
    <AppLayout>
      <Outlet />
      <Suspense>
        <Devtools />
      </Suspense>
    </AppLayout>
  )
}
