import { vi } from 'vitest'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { createMemoryHistory, RouterProvider } from '@tanstack/react-router'
import { render } from '@testing-library/react'
import { createAppRouter } from '@/router'
import { ThemeProvider } from '@/theme/theme-provider'

export function renderApp(path = '/') {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const router = createAppRouter(queryClient, createMemoryHistory({ initialEntries: [path] }))
  return render(
    <ThemeProvider>
      <QueryClientProvider client={queryClient}>
        <RouterProvider router={router} />
      </QueryClientProvider>
    </ThemeProvider>,
  )
}

// Health gets the given response; any other API call sees an empty document list.
export function stubHealth(response: Response = Response.json({ status: 'ok' })) {
  const fetchMock = vi.fn((input: string) =>
    Promise.resolve(
      new URL(input, 'http://localhost').pathname === '/api/health'
        ? response.clone()
        : Response.json({ items: [], total: 0 }),
    ),
  )
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}
