import { createFileRoute } from '@tanstack/react-router'
import { PagePlaceholder } from '@/components/page-placeholder'

export const Route = createFileRoute('/')({
  component: () => (
    <PagePlaceholder
      title="Inbox"
      description="Upload documents and follow their processing status."
    />
  ),
})
