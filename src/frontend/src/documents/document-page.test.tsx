import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { DocumentDetails, ExportJobOut } from '@/api/generated/model'
import { makeDocument, makeReview, REVIEW_ID, stubApi } from '@/test/api'
import { renderApp } from '@/test/render'

const DOC_ID = '00000000-0000-0000-0000-000000000001'

function details(overrides: Partial<DocumentDetails> = {}): DocumentDetails {
  return {
    ...makeDocument({ status: 'needs_review', page_count: 2, doc_type: 'invoice' }),
    source: 'telegram',
    source_ref: '1:2',
    history: [
      { from_status: null, to_status: 'received', reason: null, at: '2026-12-01T10:00:00Z' },
      {
        from_status: 'validating',
        to_status: 'needs_review',
        reason: 'Totals do not match',
        at: '2026-12-01T10:00:05Z',
      },
    ],
    ...overrides,
  }
}

const job: ExportJobOut = {
  id: '00000000-0000-0000-0000-0000000000f9',
  document_id: DOC_ID,
  filename: 'invoice.pdf',
  target_id: '00000000-0000-0000-0000-0000000000e9',
  target_name: 'ERP',
  status: 'failed',
  attempts: 1,
  response_status: 500,
  error: 'HTTP 500',
  created_at: '2026-12-01T10:01:00Z',
  completed_at: '2026-12-01T10:01:02Z',
}

function stub(options: { review: boolean; jobs: ExportJobOut[]; found?: boolean }) {
  stubApi((url) => {
    if (url.pathname === `/api/documents/${DOC_ID}`) {
      return options.found === false
        ? Response.json({ detail: 'Document not found' }, { status: 404 })
        : Response.json(details())
    }
    if (url.pathname === `/api/documents/${DOC_ID}/review`) {
      return options.review
        ? Response.json(makeReview())
        : Response.json({ detail: 'No review' }, { status: 404 })
    }
    if (url.pathname === '/api/exports') {
      return Response.json({ items: options.jobs, total: options.jobs.length })
    }
    return undefined
  })
}

describe('Document page', () => {
  it('shows the file, history, review link and exports', async () => {
    stub({ review: true, jobs: [job] })
    renderApp(`/documents/${DOC_ID}`)

    expect(await screen.findByRole('heading', { name: 'invoice.pdf' })).toBeInTheDocument()
    expect(screen.getByText('Telegram')).toBeInTheDocument()
    expect(screen.getByText('Totals do not match')).toBeInTheDocument()
    expect(document.querySelector('iframe')).toHaveAttribute(
      'src',
      `/api/documents/${DOC_ID}/file#view=FitH&navpanes=0`,
    )
    expect(await screen.findByRole('link', { name: 'Open review' })).toHaveAttribute(
      'href',
      `/review/${REVIEW_ID}`,
    )
    const heading = await screen.findByRole('heading', { name: 'Exports' })
    const exports = within(heading.parentElement ?? document.body)
    expect(exports.getByText('ERP')).toBeInTheDocument()
    expect(exports.getByText('HTTP 500')).toBeInTheDocument()
  })

  it('works without a review or exports', async () => {
    stub({ review: false, jobs: [] })
    renderApp(`/documents/${DOC_ID}`)

    expect(await screen.findByRole('heading', { name: 'invoice.pdf' })).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Open review' })).not.toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Exports' })).not.toBeInTheDocument()
  })

  it('reports a missing document', async () => {
    stub({ review: false, jobs: [], found: false })
    renderApp(`/documents/${DOC_ID}`)

    expect(await screen.findByText('Document not found.')).toBeInTheDocument()
  })
})
