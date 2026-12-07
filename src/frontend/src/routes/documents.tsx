import { createFileRoute } from '@tanstack/react-router'
import { PagePlaceholder } from '@/components/page-placeholder'

export const Route = createFileRoute('/documents')({
  component: () => <PagePlaceholder title="Documents" description="All documents with filters." />,
})
