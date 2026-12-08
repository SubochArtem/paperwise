import { createFileRoute } from '@tanstack/react-router'
import { ReviewPage } from '@/review/review-page'

export const Route = createFileRoute('/review/$reviewId')({
  component: ReviewRoute,
})

function ReviewRoute() {
  const { reviewId } = Route.useParams()
  return <ReviewPage reviewId={reviewId} />
}
