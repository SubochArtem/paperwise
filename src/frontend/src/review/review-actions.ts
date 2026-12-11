import { useQueryClient } from '@tanstack/react-query'
import { useNavigate } from '@tanstack/react-router'
import { ApiError } from '@/api/client'
import type { ApproveRequest, HTTPValidationError, ReviewDetail } from '@/api/generated/model'
import {
  getGetReviewQueryKey,
  getListReviewsQueryKey,
  getListReviewsQueryOptions,
  useApproveReview,
  useRejectReview,
} from '@/api/generated/review/review'

type ErrorKind = 'invalid' | 'completed' | 'failed'

function errorKind(error: unknown): ErrorKind {
  if (error instanceof ApiError && error.status === 422) return 'invalid'
  if (error instanceof ApiError && error.status === 409) return 'completed'
  return 'failed'
}

export function validationLocs(error: unknown): (readonly (string | number)[])[] {
  if (!(error instanceof ApiError) || error.status !== 422) return []
  const body = error.body as HTTPValidationError | undefined
  return (body?.detail ?? []).map((d) => d.loc)
}

export function useReviewActions(detail: ReviewDetail) {
  const queryClient = useQueryClient()
  const navigate = useNavigate()

  // The queue keeps its order, so after a decision the next pending review is first.
  const finish = async () => {
    await queryClient.invalidateQueries({ queryKey: getListReviewsQueryKey() })
    await queryClient.invalidateQueries({ queryKey: getGetReviewQueryKey(detail.id) })
    const next = await queryClient
      .query(getListReviewsQueryOptions({ status: 'pending', limit: 1 }))
      .catch(() => undefined)
    const nextId = next?.status === 200 ? next.data.items[0]?.id : undefined
    await (nextId
      ? navigate({ to: '/review/$reviewId', params: { reviewId: nextId } })
      : navigate({ to: '/review' }))
  }
  const onError = (error: unknown) => {
    if (errorKind(error) === 'completed') {
      void queryClient.invalidateQueries({ queryKey: getGetReviewQueryKey(detail.id) })
    }
  }

  const approveMutation = useApproveReview({ mutation: { onSuccess: finish, onError } })
  const rejectMutation = useRejectReview({ mutation: { onSuccess: finish, onError } })
  const error = approveMutation.error ?? rejectMutation.error

  return {
    busy: approveMutation.isPending || rejectMutation.isPending,
    approving: approveMutation.isPending,
    rejecting: rejectMutation.isPending,
    error: error ? errorKind(error) : null,
    invalidLocs: validationLocs(approveMutation.error),
    approve: (data: ApproveRequest) => {
      rejectMutation.reset()
      approveMutation.mutate({ reviewId: detail.id, data })
    },
    reject: (reason: string) => {
      approveMutation.reset()
      rejectMutation.mutate({ reviewId: detail.id, data: { reason } })
    },
  }
}
