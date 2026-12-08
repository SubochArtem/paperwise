import { createFileRoute } from '@tanstack/react-router'
import type { JobStatus } from '@/api/generated/model'
import { ExportsPage } from '@/export/exports-page'
import { jobStatuses } from '@/export/jobs'

interface ExportsSearch {
  status?: JobStatus
  page?: number
}

function validateSearch(search: Record<string, unknown>): ExportsSearch {
  const status = jobStatuses.find((s) => s === search.status)
  const page = Number(search.page)
  return { status, page: Number.isInteger(page) && page > 1 ? page : undefined }
}

export const Route = createFileRoute('/exports')({
  validateSearch,
  component: ExportsRoute,
})

function ExportsRoute() {
  const { status, page = 1 } = Route.useSearch()
  const navigate = Route.useNavigate()
  return (
    <ExportsPage
      status={status}
      page={page}
      onFilter={(next) => {
        void navigate({ search: { status: next } })
      }}
      onPage={(next) => {
        void navigate({ search: (prev) => ({ ...prev, page: next > 1 ? next : undefined }) })
      }}
    />
  )
}
