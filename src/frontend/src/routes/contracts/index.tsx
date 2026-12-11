import { createFileRoute } from '@tanstack/react-router'
import { ContractsPage } from '@/contracts/contracts-page'

interface ContractsSearch {
  page?: number
}

function validateSearch(search: Record<string, unknown>): ContractsSearch {
  const page = Number(search.page)
  return { page: Number.isInteger(page) && page > 1 ? page : undefined }
}

export const Route = createFileRoute('/contracts/')({
  validateSearch,
  component: ContractsRoute,
})

function ContractsRoute() {
  const { page = 1 } = Route.useSearch()
  const navigate = Route.useNavigate()
  return (
    <ContractsPage
      page={page}
      onPage={(next) => {
        void navigate({ search: { page: next > 1 ? next : undefined } })
      }}
    />
  )
}
