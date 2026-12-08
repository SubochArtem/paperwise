import { QueryClientProvider } from '@tanstack/react-query'
import { RouterProvider } from '@tanstack/react-router'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { endExpiredSession } from '@/auth/session'
import '@/i18n'
import { createQueryClient } from '@/lib/query-client'
import { createAppRouter } from '@/router'
import { ThemeProvider } from '@/theme/theme-provider'
import './index.css'

const queryClient = createQueryClient(() => {
  endExpiredSession(queryClient, router)
})
const router = createAppRouter(queryClient)

const root = document.getElementById('root')
if (!root) throw new Error('Root element #root not found')

createRoot(root).render(
  <StrictMode>
    <ThemeProvider>
      <QueryClientProvider client={queryClient}>
        <RouterProvider router={router} />
      </QueryClientProvider>
    </ThemeProvider>
  </StrictMode>,
)
