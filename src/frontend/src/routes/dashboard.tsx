import { createFileRoute } from '@tanstack/react-router'
import { PagePlaceholder } from '@/components/page-placeholder'

export const Route = createFileRoute('/dashboard')({
  component: () => (
    <PagePlaceholder
      title="Dashboard"
      description="Volume, STP rate, cost and time per document."
    />
  ),
})
