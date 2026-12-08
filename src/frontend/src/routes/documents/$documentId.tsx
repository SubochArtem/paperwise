import { createFileRoute } from '@tanstack/react-router'
import { DocumentPage } from '@/documents/document-page'

export const Route = createFileRoute('/documents/$documentId')({
  component: DocumentRoute,
})

function DocumentRoute() {
  const { documentId } = Route.useParams()
  return <DocumentPage documentId={documentId} />
}
