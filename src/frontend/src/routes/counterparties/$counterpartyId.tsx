import { createFileRoute } from '@tanstack/react-router'
import { CounterpartyPage } from '@/counterparties/counterparty-page'

export const Route = createFileRoute('/counterparties/$counterpartyId')({
  component: CounterpartyRoute,
})

function CounterpartyRoute() {
  const { counterpartyId } = Route.useParams()
  return <CounterpartyPage counterpartyId={counterpartyId} />
}
