import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { ExportJobOut, ExportTargetIn, ExportTargetOut } from '@/api/generated/model'
import { stubApi } from '@/test/api'
import { renderApp } from '@/test/render'

const TARGET_ID = '00000000-0000-0000-0000-0000000000e1'
const JOB_ID = '00000000-0000-0000-0000-0000000000f1'

function makeTarget(overrides: Partial<ExportTargetOut> = {}): ExportTargetOut {
  return {
    id: TARGET_ID,
    name: 'ERP',
    enabled: true,
    config: { kind: 'webhook', url: 'https://erp.example.com/hook', has_secret: false },
    created_at: '2026-12-01T00:00:00Z',
    updated_at: '2026-12-01T00:00:00Z',
    ...overrides,
  }
}

function makeJob(overrides: Partial<ExportJobOut> = {}): ExportJobOut {
  return {
    id: JOB_ID,
    document_id: '00000000-0000-0000-0000-000000000001',
    filename: 'invoice-7.pdf',
    target_id: TARGET_ID,
    target_name: 'ERP',
    status: 'failed',
    attempts: 1,
    response_status: 400,
    error: 'HTTP 400',
    created_at: '2026-12-01T10:00:00Z',
    completed_at: '2026-12-01T10:00:02Z',
    ...overrides,
  }
}

function bodyOf(init: RequestInit): unknown {
  return typeof init.body === 'string' ? JSON.parse(init.body) : undefined
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('Export targets settings', () => {
  it('creates a target with a signing secret', async () => {
    const targets: ExportTargetOut[] = []
    const sent: ExportTargetIn[] = []
    stubApi((url, init) => {
      if (url.pathname !== '/api/export-targets') return undefined
      if (init.method === 'POST') {
        const body = bodyOf(init) as ExportTargetIn
        sent.push(body)
        targets.push(
          makeTarget({ name: body.name, config: { ...makeTarget().config, has_secret: true } }),
        )
        return Response.json(targets[0], { status: 201 })
      }
      return Response.json(targets)
    })
    renderApp('/settings')

    expect(await screen.findByText(/No targets yet/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Add target' }))
    await userEvent.type(screen.getByLabelText('Name'), 'ERP')
    await userEvent.type(screen.getByLabelText('Webhook URL'), 'https://erp.example.com/hook')
    await userEvent.type(screen.getByLabelText('Signing secret'), 's3cret')
    await userEvent.click(screen.getByRole('button', { name: 'Create' }))

    expect(await screen.findByText('Requests are signed (HMAC-SHA256)')).toBeInTheDocument()
    expect(screen.queryByRole('form')).not.toBeInTheDocument()
    expect(sent).toEqual([
      {
        name: 'ERP',
        enabled: true,
        config: { kind: 'webhook', url: 'https://erp.example.com/hook', secret: 's3cret' },
      },
    ])
  })

  it('disables a target and explains why it cannot be deleted', async () => {
    let target = makeTarget()
    const updates: ExportTargetIn[] = []
    stubApi((url, init) => {
      if (url.pathname === '/api/export-targets') return Response.json([target])
      if (url.pathname !== `/api/export-targets/${TARGET_ID}`) return undefined
      if (init.method === 'PUT') {
        const body = bodyOf(init) as ExportTargetIn
        updates.push(body)
        target = { ...target, enabled: body.enabled ?? true }
        return Response.json(target)
      }
      if (init.method === 'DELETE') {
        return Response.json({ detail: 'Target has export jobs' }, { status: 409 })
      }
      return undefined
    })
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    renderApp('/settings')

    await userEvent.click(await screen.findByRole('button', { name: 'Disable' }))
    expect(await screen.findByRole('button', { name: 'Enable' })).toBeInTheDocument()
    expect(screen.getByText('Disabled')).toBeInTheDocument()
    expect(updates).toEqual([
      { name: 'ERP', enabled: false, config: { kind: 'webhook', url: target.config.url } },
    ])

    await userEvent.click(screen.getByRole('button', { name: 'Delete' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('cannot be deleted')
  })

  it('keeps the stored secret unless a new one is typed', async () => {
    const updates: ExportTargetIn[] = []
    const target = makeTarget({ config: { ...makeTarget().config, has_secret: true } })
    stubApi((url, init) => {
      if (url.pathname === '/api/export-targets') return Response.json([target])
      if (url.pathname === `/api/export-targets/${TARGET_ID}` && init.method === 'PUT') {
        updates.push(bodyOf(init) as ExportTargetIn)
        return Response.json(target)
      }
      return undefined
    })
    renderApp('/settings')

    await userEvent.click(await screen.findByRole('button', { name: 'Edit' }))
    const form = screen.getByRole('form', { name: 'Edit export target' })
    const name = within(form).getByLabelText('Name')
    await userEvent.clear(name)
    await userEvent.type(name, 'ERP prod')
    await userEvent.click(within(form).getByRole('button', { name: 'Save' }))

    await waitFor(() => {
      expect(updates).toHaveLength(1)
    })
    expect(updates[0]).toEqual({
      name: 'ERP prod',
      enabled: true,
      config: { kind: 'webhook', url: target.config.url },
    })
  })
})

describe('Exports page', () => {
  it('filters by status through the URL and retries a failed job', async () => {
    let job = makeJob()
    const fetchMock = stubApi((url, init) => {
      if (url.pathname === '/api/exports') {
        const status = url.searchParams.get('status')
        const items = !status || status === job.status ? [job] : []
        return Response.json({ items, total: items.length })
      }
      if (url.pathname === `/api/exports/${JOB_ID}/retry` && init.method === 'POST') {
        job = { ...job, status: 'pending', completed_at: null }
        return new Response(null, { status: 202 })
      }
      return undefined
    })
    const { router } = renderApp('/exports')

    const row = (await screen.findByRole('link', { name: 'invoice-7.pdf' })).closest('tr')
    expect(row).not.toBeNull()
    expect(within(row as HTMLElement).getByText('HTTP 400')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Succeeded' }))
    expect(await screen.findByText('No exports with this status.')).toBeInTheDocument()
    expect(router.state.location.search).toEqual({ status: 'succeeded' })
    expect(fetchMock.mock.calls.some(([input]) => input.includes('status=succeeded'))).toBe(true)

    await userEvent.click(screen.getByRole('button', { name: 'All' }))
    await userEvent.click(await screen.findByRole('button', { name: 'Retry' }))

    await waitFor(() => {
      expect(screen.queryByRole('button', { name: 'Retry' })).not.toBeInTheDocument()
    })
    const table = screen.getByRole('table')
    expect(within(table).getByText('Pending')).toBeInTheDocument()
  })
})
