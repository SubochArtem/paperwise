import { createFileRoute } from '@tanstack/react-router'
import { ContractPage } from '@/contracts/contract-page'

export const Route = createFileRoute('/contracts/$documentId')({
  component: ContractRoute,
})

function ContractRoute() {
  const { documentId } = Route.useParams()
  return <ContractPage documentId={documentId} />
}
