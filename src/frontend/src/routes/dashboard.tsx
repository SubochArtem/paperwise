import { createFileRoute } from '@tanstack/react-router'
import { DashboardPage } from '@/dashboard/dashboard-page'
import { periods, type Period } from '@/dashboard/periods'

interface DashboardSearch {
  days?: Period
}

function validateSearch(search: Record<string, unknown>): DashboardSearch {
  return { days: periods.find((p) => p === Number(search.days)) }
}

export const Route = createFileRoute('/dashboard')({
  validateSearch,
  component: DashboardRoute,
})

function DashboardRoute() {
  const { days = 30 } = Route.useSearch()
  const navigate = Route.useNavigate()
  return (
    <DashboardPage
      days={days}
      onDays={(next) => {
        void navigate({ search: { days: next } })
      }}
    />
  )
}
