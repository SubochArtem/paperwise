import { vi } from 'vitest'
import { QueryClientProvider } from '@tanstack/react-query'
import { createMemoryHistory, RouterProvider } from '@tanstack/react-router'
import { render } from '@testing-library/react'
import { endExpiredSession } from '@/auth/session'
import { createQueryClient } from '@/lib/query-client'
import { createAppRouter } from '@/router'
import { meResponse } from '@/test/api'
import { ThemeProvider } from '@/theme/theme-provider'

export function renderApp(path = '/') {
  const queryClient = createQueryClient(() => {
    endExpiredSession(queryClient, router)
  })
  queryClient.setDefaultOptions({ queries: { retry: false } })
  const router = createAppRouter(queryClient, createMemoryHistory({ initialEntries: [path] }))
  const view = render(
    <ThemeProvider>
      <QueryClientProvider client={queryClient}>
        <RouterProvider router={router} />
      </QueryClientProvider>
    </ThemeProvider>,
  )
  return { ...view, router, queryClient }
}

// Health gets the given response, the user is logged in, any other call sees an empty list.
export function stubHealth(response: Response = Response.json({ status: 'ok' })) {
  const fetchMock = vi.fn((input: string) => {
    const path = new URL(input, 'http://localhost').pathname
    if (path === '/api/health') return Promise.resolve(response.clone())
    if (path === '/api/auth/me') return Promise.resolve(meResponse())
    return Promise.resolve(Response.json({ items: [], total: 0 }))
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}
