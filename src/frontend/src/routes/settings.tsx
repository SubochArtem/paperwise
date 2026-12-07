import { createFileRoute } from '@tanstack/react-router'
import { PagePlaceholder } from '@/components/page-placeholder'

export const Route = createFileRoute('/settings')({
  component: () => (
    <PagePlaceholder
      title="Settings"
      description="Intake channels, export targets and thresholds."
    />
  ),
})
