import { createFileRoute } from '@tanstack/react-router'
import { PagePlaceholder } from '@/components/page-placeholder'

export const Route = createFileRoute('/evals')({
  component: () => (
    <PagePlaceholder title="Evals" description="Extraction quality runs and comparisons." />
  ),
})
