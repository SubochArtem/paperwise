import { createFileRoute } from '@tanstack/react-router'
import { RunPage } from '@/evals/run-page'

export const Route = createFileRoute('/evals/$runId')({
  component: RunRoute,
})

function RunRoute() {
  const { runId } = Route.useParams()
  return <RunPage runId={runId} />
}
