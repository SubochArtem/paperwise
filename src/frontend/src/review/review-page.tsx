import { useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate } from '@tanstack/react-router'
import { ArrowLeft } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { ApiError } from '@/api/client'
import type { HTTPValidationError, ReviewDetail } from '@/api/generated/model'
import {
  getGetReviewQueryKey,
  getListReviewsQueryKey,
  getListReviewsQueryOptions,
  useApproveReview,
  useGetReview,
  useRejectReview,
} from '@/api/generated/review/review'
import { useGetIssues } from '@/api/generated/validation/validation'
import { Button } from '@/components/ui/button'
import { formatDateTime } from '@/documents/format'
import { CounterpartyPicker } from '@/review/counterparty-picker'
import { DocumentPreview } from '@/review/document-preview'
import { InvoiceEditor, Section } from '@/review/invoice-editor'
import { pathFromLoc, toForm, toInput, type InvoiceForm } from '@/review/invoice-form'
import { IssueList } from '@/review/issue-list'
import { fieldLabel } from '@/review/labels'

const REASON_MAX_LENGTH = 500

export function ReviewPage({ reviewId }: { reviewId: string }) {
  const { t } = useTranslation()
  const { data, isPending, error } = useGetReview(reviewId)

  if (isPending) return <p className="text-sm text-muted-foreground">{t('review.loading')}</p>
  if (error instanceof ApiError && error.status === 404) {
    return <Message text={t('review.notFound')} />
  }
  if (data?.status !== 200) return <Message text={t('review.loadError')} error />
  const detail = data.data
  return <ReviewWorkspace key={`${detail.id}:${detail.status}`} detail={detail} />
}

function Message({ text, error = false }: { text: string; error?: boolean }) {
  return (
    <div className="flex flex-col items-start gap-3">
      <BackLink />
      <p className={error ? 'text-sm text-destructive' : 'text-sm text-muted-foreground'}>{text}</p>
    </div>
  )
}

function BackLink() {
  const { t } = useTranslation()
  return (
    <Link
      to="/review"
      className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
    >
      <ArrowLeft className="size-4" aria-hidden />
      {t('review.back')}
    </Link>
  )
}

function ReviewWorkspace({ detail }: { detail: ReviewDetail }) {
  const { t } = useTranslation()
  const pending = detail.status === 'pending'
  const [original] = useState(() => toForm(detail.extracted))
  const [form, setForm] = useState<InvoiceForm>(() => toForm(detail.approved ?? detail.extracted))
  const [counterpartyId, setCounterpartyId] = useState(detail.counterparty_id)
  const issues = useGetIssues(detail.document_id)
  const report = issues.data?.status === 200 ? issues.data.data : undefined
  const actions = useReviewActions(detail)

  return (
    <div className="grid gap-6 xl:grid-cols-2">
      <div className="xl:sticky xl:top-8 xl:h-[calc(100svh-4rem)]">
        <DocumentPreview
          documentId={detail.document_id}
          mimeType={detail.mime_type}
          filename={detail.filename}
        />
      </div>

      <div className="flex min-w-0 flex-col gap-6">
        <header className="flex flex-col gap-2">
          <BackLink />
          <h1 className="text-2xl font-semibold">
            {detail.supplier_name ?? detail.filename ?? t('nav.review')}
          </h1>
          {detail.invoice_number && (
            <p className="text-muted-foreground">
              {t('review.fields.number')}: {detail.invoice_number}
            </p>
          )}
        </header>

        {!pending && <CompletedBanner detail={detail} />}

        <Section title={t('review.sections.issues')}>
          {issues.isPending ? (
            <p className="text-sm text-muted-foreground">{t('review.loading')}</p>
          ) : !report ? (
            <p className="text-sm text-destructive">{t('review.issuesLoadError')}</p>
          ) : report.issues.length === 0 ? (
            <p className="text-sm text-muted-foreground">{t('review.noIssues')}</p>
          ) : (
            <IssueList issues={report.issues} />
          )}
        </Section>

        <Section title={t('review.sections.counterparty')}>
          <CounterpartyPicker
            value={counterpartyId}
            onChange={pending ? setCounterpartyId : undefined}
          />
        </Section>

        <InvoiceEditor
          form={form}
          original={original}
          issues={report?.issues ?? []}
          serverErrors={actions.invalidPaths}
          onChange={pending ? setForm : undefined}
        />

        {pending && (
          <ReviewActions
            actions={actions}
            onApprove={() => {
              actions.approve(
                form,
                counterpartyId === detail.counterparty_id ? undefined : counterpartyId,
              )
            }}
          />
        )}
        {!pending && detail.corrections.length > 0 && (
          <Section title={t('review.sections.corrections')}>
            <ul className="flex flex-col gap-1 text-sm">
              {detail.corrections.map((c) => (
                <li key={c.field_path}>
                  <span className="font-medium">{fieldLabel(t, c.field_path)}: </span>
                  <span className="text-muted-foreground line-through">
                    {c.old_value ?? '—'}
                  </span> → {c.new_value ?? '—'}
                </li>
              ))}
            </ul>
          </Section>
        )}
      </div>
    </div>
  )
}

function CompletedBanner({ detail }: { detail: ReviewDetail }) {
  const { t, i18n } = useTranslation()
  const date = detail.completed_at ? formatDateTime(detail.completed_at, i18n.language) : ''
  const rejected = detail.status === 'rejected'
  return (
    <div
      className={
        rejected
          ? 'rounded-lg border border-destructive/30 bg-destructive/5 p-3 text-sm'
          : 'rounded-lg border bg-muted/40 p-3 text-sm'
      }
    >
      <p className="font-medium">
        {rejected
          ? t('review.completed.rejected', { date })
          : t('review.completed.approved', { date })}
      </p>
      {rejected && detail.rejection_reason && (
        <p>{t('review.completed.reason', { reason: detail.rejection_reason })}</p>
      )}
      {!rejected && detail.corrections.length === 0 && (
        <p className="text-muted-foreground">{t('review.completed.noCorrections')}</p>
      )}
    </div>
  )
}

type ErrorKind = 'invalid' | 'completed' | 'failed'

function errorKind(error: unknown): ErrorKind {
  if (error instanceof ApiError && error.status === 422) return 'invalid'
  if (error instanceof ApiError && error.status === 409) return 'completed'
  return 'failed'
}

function invalidPathsOf(error: unknown): string[] {
  if (!(error instanceof ApiError) || error.status !== 422) return []
  const body = error.body as HTTPValidationError | undefined
  return (body?.detail ?? []).flatMap((d) => pathFromLoc(d.loc) ?? [])
}

function useReviewActions(detail: ReviewDetail) {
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
    invalidPaths: invalidPathsOf(approveMutation.error),
    approve: (form: InvoiceForm, counterpartyId: string | null | undefined) => {
      rejectMutation.reset()
      approveMutation.mutate({
        reviewId: detail.id,
        data: {
          invoice: toInput(form),
          ...(counterpartyId === undefined ? {} : { counterparty_id: counterpartyId }),
        },
      })
    },
    reject: (reason: string) => {
      approveMutation.reset()
      rejectMutation.mutate({ reviewId: detail.id, data: { reason } })
    },
  }
}

type ReviewActionsState = ReturnType<typeof useReviewActions>

function ReviewActions({
  actions,
  onApprove,
}: {
  actions: ReviewActionsState
  onApprove: () => void
}) {
  const { t } = useTranslation()
  const [rejecting, setRejecting] = useState(false)
  const [reason, setReason] = useState('')

  return (
    <div className="sticky bottom-0 flex flex-col gap-3 border-t bg-background py-4">
      {actions.error && (
        <p role="alert" className="text-sm text-destructive">
          {t(`review.errors.${actions.error}`)}
        </p>
      )}
      {rejecting ? (
        <form
          className="flex flex-col gap-2"
          onSubmit={(event) => {
            event.preventDefault()
            actions.reject(reason.trim())
          }}
        >
          <label htmlFor="reject-reason" className="text-sm font-medium">
            {t('review.actions.reason')}
          </label>
          <textarea
            id="reject-reason"
            autoFocus
            required
            maxLength={REASON_MAX_LENGTH}
            rows={3}
            value={reason}
            onChange={(event) => {
              setReason(event.target.value)
            }}
            className="w-full rounded-lg border border-input bg-transparent px-2.5 py-1.5 text-sm outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50 dark:bg-input/30"
          />
          <div className="flex gap-2">
            <Button
              type="submit"
              variant="destructive"
              disabled={actions.busy || reason.trim() === ''}
            >
              {actions.rejecting
                ? t('review.actions.rejecting')
                : t('review.actions.confirmReject')}
            </Button>
            <Button
              type="button"
              variant="ghost"
              onClick={() => {
                setRejecting(false)
              }}
            >
              {t('review.actions.cancel')}
            </Button>
          </div>
        </form>
      ) : (
        <div className="flex gap-2">
          <Button type="button" disabled={actions.busy} onClick={onApprove}>
            {actions.approving ? t('review.actions.approving') : t('review.actions.approve')}
          </Button>
          <Button
            type="button"
            variant="outline"
            disabled={actions.busy}
            onClick={() => {
              setRejecting(true)
            }}
          >
            {t('review.actions.reject')}
          </Button>
        </div>
      )}
    </div>
  )
}
