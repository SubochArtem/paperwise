import { createFileRoute } from '@tanstack/react-router'
import { ComparePage } from '@/evals/compare-page'

interface CompareSearch {
  base: string
  other: string
}

function validateSearch(search: Record<string, unknown>): CompareSearch {
  return {
    base: typeof search.base === 'string' ? search.base : '',
    other: typeof search.other === 'string' ? search.other : '',
  }
}

export const Route = createFileRoute('/evals/compare')({
  validateSearch,
  component: CompareRoute,
})

function CompareRoute() {
  const { base, other } = Route.useSearch()
  return <ComparePage base={base} other={other} />
}
