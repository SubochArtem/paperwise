import { createFileRoute } from '@tanstack/react-router'
import { PagePlaceholder } from '@/components/page-placeholder'

export const Route = createFileRoute('/counterparties')({
  component: () => (
    <PagePlaceholder title="Counterparties" description="Supplier and customer registry." />
  ),
})
