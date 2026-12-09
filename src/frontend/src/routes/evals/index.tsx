import { createFileRoute } from '@tanstack/react-router'
import { RunsPage } from '@/evals/runs-page'

interface EvalsSearch {
  page?: number
}

function validateSearch(search: Record<string, unknown>): EvalsSearch {
  const page = Number(search.page)
  return { page: Number.isInteger(page) && page > 1 ? page : undefined }
}

export const Route = createFileRoute('/evals/')({
  validateSearch,
  component: EvalsRoute,
})

function EvalsRoute() {
  const { page = 1 } = Route.useSearch()
  const navigate = Route.useNavigate()
  return (
    <RunsPage
      page={page}
      onPage={(next) => {
        void navigate({ search: { page: next > 1 ? next : undefined } })
      }}
    />
  )
}
