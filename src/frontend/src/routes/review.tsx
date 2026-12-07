import { createFileRoute } from '@tanstack/react-router'
import { PagePlaceholder } from '@/components/page-placeholder'

export const Route = createFileRoute('/review')({
  component: () => (
    <PagePlaceholder title="Review" description="Documents waiting for human review." />
  ),
})
