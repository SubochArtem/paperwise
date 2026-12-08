import { createFileRoute } from '@tanstack/react-router'
import { NewCounterpartyPage } from '@/counterparties/counterparty-page'

export const Route = createFileRoute('/counterparties/new')({
  component: NewCounterpartyPage,
})
