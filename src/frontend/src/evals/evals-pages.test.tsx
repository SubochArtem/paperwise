import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { EvalResultOut, EvalRunDetail, RunSummary } from '@/api/generated/model'
import { stubApi } from '@/test/api'
import { renderApp } from '@/test/render'

const summary: RunSummary = {
  samples: 2,
  failed: 0,
  doc_type_accuracy: 1,
  field_accuracy: 0.9,
  exact_match_rate: 0.5,
  stp_rate: 0.5,
  expected_stp_rate: 0.75,
  unsafe_auto: 1,
  expected_issues: 2,
  detected_issues: 1,
  issue_recall: 0.5,
  missed_issues: { invalid_tax_id: 1 },
  unexpected_issues: { 'risk_flag:jurisdiction': 2 },
  field_errors: { 'totals.gross': 1 },
  total_cost: '0.002',
  cost_per_document: '0.001',
  latency_ms_mean: 1500,
  latency_ms_p95: 2000,
  by_variant: { text: { samples: 2, field_accuracy: 0.9, exact_match_rate: 0.5, stp_rate: 0.5 } },
}

function makeResult(overrides: Partial<EvalResultOut> = {}): EvalResultOut {
  return {
    sample_id: 'sample-001',
    file: 'samples/001.pdf',
    attributes: { variant: 'text' },
    expected_doc_type: 'invoice',
    doc_type: 'invoice',
    input_mode: 'text',
    fields_total: 20,
    field_accuracy: 1,
    exact_match: true,
    field_errors: [],
    expected_issues: [],
    issues: [],
    missed_issues: [],
    unexpected_issues: [],
    decision: 'auto',
    expected_decision: 'auto',
    model: 'deepseek-flash',
    tokens_in: 100,
    tokens_cached: 0,
    tokens_out: 50,
    cost: '0.001',
    latency_ms: 1200,
    error: null,
    ...overrides,
  }
}

function makeRun(overrides: Partial<EvalRunDetail> = {}): EvalRunDetail {
  return {
    id: '00000000-0000-0000-0000-0000000000a1',
    dataset: '../evals/data/generated/synthetic',
    dataset_options: {},
    model: 'deepseek-flash',
    prompt_version: 'invoice-v2',
    label: null,
    status: 'completed',
    sample_count: 2,
    summary,
    error: null,
    started_at: '2026-12-01T10:00:00Z',
    finished_at: '2026-12-01T10:05:00Z',
    results: [
      makeResult(),
      makeResult({
        sample_id: 'sample-002',
        exact_match: false,
        field_accuracy: 0.9,
        field_errors: [{ path: 'totals.gross', expected: '120.00', actual: '12.00' }],
      }),
    ],
    ...overrides,
  }
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('Evals', () => {
  it('lists runs and links to the selected pair for comparison', async () => {
    const older = makeRun({ label: 'baseline' })
    const newer = makeRun({
      id: '00000000-0000-0000-0000-0000000000a2',
      label: 'candidate',
      started_at: '2026-12-02T10:00:00Z',
    })
    stubApi((url) =>
      url.pathname === '/api/evals/runs'
        ? Response.json({ items: [newer, older], total: 2 })
        : undefined,
    )

    renderApp('/evals')

    await userEvent.click(await screen.findByRole('checkbox', { name: 'Select run candidate' }))
    await userEvent.click(screen.getByRole('checkbox', { name: 'Select run baseline' }))

    const link = screen.getByRole('link', { name: 'Compare' })
    const href = new URL(link.getAttribute('href') ?? '', 'http://localhost')
    expect(href.searchParams.get('base')).toBe(older.id)
    expect(href.searchParams.get('other')).toBe(newer.id)
  })

  it('shows run metrics and expands a sample with wrong fields', async () => {
    const run = makeRun()
    stubApi((url) =>
      url.pathname === `/api/evals/runs/${run.id}` ? Response.json(run) : undefined,
    )

    renderApp(`/evals/${run.id}`)

    expect(await screen.findByText('ceiling 75%')).toBeInTheDocument()
    expect(screen.getByText('risk_flag:jurisdiction')).toBeInTheDocument()
    expect(screen.queryByText('sample-001')).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'sample-002' }))
    const row = screen.getByText('12.00').closest('tr')
    expect(row).not.toBeNull()
    expect(within(row as HTMLElement).getByText('120.00')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'All' }))
    expect(screen.getByText('sample-001')).toBeInTheDocument()
  })

  it('compares two runs and lists samples that got worse', async () => {
    const base = makeRun({ label: 'baseline' })
    const other = makeRun({
      id: '00000000-0000-0000-0000-0000000000a2',
      label: 'candidate',
      summary: { ...summary, unsafe_auto: 3, field_accuracy: 0.95 },
      results: [
        makeResult({
          field_errors: [{ path: 'number', expected: '1', actual: '7' }],
          exact_match: false,
        }),
        makeResult({
          sample_id: 'sample-002',
          exact_match: false,
          field_accuracy: 0.9,
          field_errors: [{ path: 'totals.gross', expected: '120.00', actual: '12.00' }],
        }),
      ],
    })
    stubApi((url) => {
      if (url.pathname === `/api/evals/runs/${base.id}`) return Response.json(base)
      if (url.pathname === `/api/evals/runs/${other.id}`) return Response.json(other)
      return undefined
    })

    renderApp(`/evals/compare?base=${base.id}&other=${other.id}`)

    expect(await screen.findByText('+5 pp')).toBeInTheDocument()
    expect(screen.getByText('+2')).toBeInTheDocument()
    expect(screen.getByText('sample-001')).toBeInTheDocument()
    expect(screen.getByText('0 → 1')).toBeInTheDocument()
  })
})
