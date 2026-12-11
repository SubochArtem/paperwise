import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import type { ApproveRequest, IssueOut, ReviewDetail } from '@/api/generated/model'
import { issuesReport, makeInvoice, makeReview, REVIEW_ID, reviewList, stubApi } from '@/test/api'
import { renderApp } from '@/test/render'

const REVIEW_PATH = `/api/reviews/${REVIEW_ID}`
const NEXT_ID = '00000000-0000-0000-0000-0000000000b2'
const COUNTERPARTY_ID = '00000000-0000-0000-0000-0000000000c1'

const netMismatch: IssueOut = {
  rule: 'line_net_mismatch',
  severity: 'error',
  field_path: 'lines[0].net_amount',
  message: 'Line 1: quantity x unit price is 125.00, the document says 120.00',
  params: { expected: '125.00', actual: '120.00' },
}

interface Options {
  review?: ReviewDetail
  issues?: IssueOut[]
  approve?: (body: ApproveRequest) => Response
  reject?: (body: { reason: string }) => Response
  pending?: ReviewDetail[]
}

function stubReview({
  review = makeReview(),
  issues = [netMismatch],
  approve,
  reject,
  pending = [],
}: Options = {}) {
  return stubApi((url, init) => {
    const body = typeof init.body === 'string' ? (JSON.parse(init.body) as unknown) : undefined
    if (url.pathname === `${REVIEW_PATH}/approve` && approve) {
      return approve(body as ApproveRequest)
    }
    if (url.pathname === `${REVIEW_PATH}/reject` && reject) {
      return reject(body as { reason: string })
    }
    if (url.pathname === REVIEW_PATH) return Response.json(review)
    if (url.pathname === `/api/reviews/${NEXT_ID}`) {
      return Response.json(makeReview({ id: NEXT_ID, filename: 'next.pdf' }))
    }
    if (url.pathname === '/api/reviews') return reviewList(pending)
    if (url.pathname === `/api/documents/${review.document_id}/issues`) {
      return issuesReport(issues)
    }
    if (url.pathname === `/api/counterparties/${COUNTERPARTY_ID}`) {
      return Response.json({
        id: COUNTERPARTY_ID,
        name: 'Paper Yard LLC',
        tax_id: '190000001',
        aliases: [],
        created_at: '2026-11-01T00:00:00Z',
        updated_at: '2026-11-01T00:00:00Z',
      })
    }
    if (url.pathname === '/api/counterparties') {
      return Response.json({
        items: [
          {
            id: COUNTERPARTY_ID,
            name: 'Paper Yard LLC',
            tax_id: '190000001',
            aliases: [],
            created_at: '2026-11-01T00:00:00Z',
            updated_at: '2026-11-01T00:00:00Z',
          },
        ],
        total: 1,
      })
    }
    return undefined
  })
}

describe('review page', () => {
  it('shows the document, extracted fields and translated issues', async () => {
    stubReview()
    renderApp(`/review/${REVIEW_ID}`)

    expect(await screen.findByLabelText('Number')).toHaveValue('INV-7')
    expect(document.querySelector('iframe')).toHaveAttribute(
      'src',
      '/api/documents/00000000-0000-0000-0000-000000000001/file#view=FitH&navpanes=0',
    )
    expect(screen.getByLabelText('Issue date')).toHaveValue('2026-11-30')
    expect(
      await screen.findByText('Quantity × unit price is 125.00, the document says 120.00.'),
    ).toBeInTheDocument()
    expect(screen.getAllByLabelText('Net')[0]).toHaveAttribute('aria-invalid', 'true')
    expect(screen.getByText(/Not linked/)).toBeInTheDocument()
  })

  it('approves the edited invoice and opens the next pending review', async () => {
    let approved: ApproveRequest | undefined
    stubReview({
      approve: (body) => {
        approved = body
        return Response.json(makeReview({ status: 'approved' }))
      },
      pending: [makeReview({ id: NEXT_ID })],
    })
    const { router } = renderApp(`/review/${REVIEW_ID}`)

    const net = (await screen.findAllByLabelText('Net'))[0]
    if (!net) throw new Error('no net field')
    await userEvent.clear(net)
    await userEvent.type(net, '130.00')
    expect(net).not.toHaveAttribute('aria-invalid')
    await userEvent.clear(screen.getByLabelText('Number'))
    await userEvent.click(screen.getByRole('button', { name: 'Approve' }))

    await waitFor(() => {
      expect(router.state.location.pathname).toBe(`/review/${NEXT_ID}`)
    })
    expect(approved?.invoice?.lines?.[0]?.net_amount).toBe('130.00')
    expect(approved?.invoice?.number).toBeNull()
    expect(approved && 'counterparty_id' in approved).toBe(false)
  })

  it('sends a counterparty chosen by the reviewer', async () => {
    let approved: ApproveRequest | undefined
    stubReview({
      approve: (body) => {
        approved = body
        return Response.json(makeReview({ status: 'approved' }))
      },
    })
    const { router } = renderApp(`/review/${REVIEW_ID}`)

    await userEvent.click(await screen.findByRole('button', { name: 'Change' }))
    await userEvent.click(await screen.findByRole('button', { name: /Paper Yard LLC/ }))
    expect(await screen.findByText('Paper Yard LLC')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Approve' }))

    await waitFor(() => {
      expect(router.state.location.pathname).toBe('/review')
    })
    expect(approved?.counterparty_id).toBe(COUNTERPARTY_ID)
  })

  it('highlights fields the server rejected', async () => {
    stubReview({
      approve: () =>
        Response.json(
          {
            detail: [
              {
                loc: ['body', 'invoice', 'gross_total'],
                msg: 'Invalid amount',
                type: 'value_error',
              },
            ],
          },
          { status: 422 },
        ),
    })
    renderApp(`/review/${REVIEW_ID}`)

    const total = await screen.findByLabelText('Total')
    await userEvent.clear(total)
    await userEvent.type(total, 'abc')
    await userEvent.click(screen.getByRole('button', { name: 'Approve' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Check the highlighted fields')
    expect(total).toHaveAttribute('aria-invalid', 'true')
  })

  it('rejects with a reason and returns to the queue', async () => {
    let reason: string | undefined
    stubReview({
      reject: (body) => {
        reason = body.reason
        return Response.json(makeReview({ status: 'rejected' }))
      },
    })
    const { router } = renderApp(`/review/${REVIEW_ID}`)

    await userEvent.click(await screen.findByRole('button', { name: 'Reject' }))
    const confirm = screen.getByRole('button', { name: 'Reject document' })
    expect(confirm).toBeDisabled()
    await userEvent.type(screen.getByLabelText('Rejection reason'), ' Not our invoice ')
    await userEvent.click(confirm)

    await waitFor(() => {
      expect(router.state.location.pathname).toBe('/review')
    })
    expect(reason).toBe('Not our invoice')
  })

  it('reports a review completed by someone else', async () => {
    stubReview({ approve: () => new Response(null, { status: 409 }) })
    renderApp(`/review/${REVIEW_ID}`)

    await userEvent.click(await screen.findByRole('button', { name: 'Approve' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('already been completed')
  })

  it('shows a completed review read-only with its corrections', async () => {
    stubReview({
      review: makeReview({
        status: 'approved',
        completed_at: '2026-12-02T09:00:00Z',
        approved: makeInvoice({ number: 'INV-8' }),
        corrections: [{ field_path: 'number', old_value: 'INV-7', new_value: 'INV-8' }],
      }),
    })
    renderApp(`/review/${REVIEW_ID}`)

    expect(await screen.findByLabelText(/^Number/)).toHaveValue('INV-8')
    expect(screen.getByLabelText(/^Number/)).toHaveAttribute('readonly')
    expect(screen.queryByRole('button', { name: 'Approve' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Change' })).not.toBeInTheDocument()
    const corrections = screen.getByRole('heading', { name: 'Corrections' }).parentElement
    if (!corrections) throw new Error('no corrections section')
    expect(within(corrections).getByText('INV-7')).toBeInTheDocument()
  })

  it('shows not found for an unknown review', async () => {
    stubApi((url) =>
      url.pathname === REVIEW_PATH
        ? Response.json({ detail: 'Review not found' }, { status: 404 })
        : undefined,
    )
    renderApp(`/review/${REVIEW_ID}`)

    expect(await screen.findByText('Review not found.')).toBeInTheDocument()
  })
})

describe('review queue', () => {
  it('lists pending reviews and switches to completed ones', async () => {
    const requests: URL[] = []
    stubApi((url) => {
      if (url.pathname !== '/api/reviews') return undefined
      requests.push(url)
      return url.searchParams.get('status') === 'pending'
        ? reviewList([makeReview()])
        : reviewList([])
    })
    renderApp('/review')

    const link = await screen.findByRole('link', { name: 'invoice.pdf' })
    expect(link).toHaveAttribute('href', `/review/${REVIEW_ID}`)
    expect(screen.getByText('150.00 BYN')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Approved' }))

    expect(await screen.findByText('No approved documents yet.')).toBeInTheDocument()
    expect(requests.at(-1)?.searchParams.get('status')).toBe('approved')
  })
})
