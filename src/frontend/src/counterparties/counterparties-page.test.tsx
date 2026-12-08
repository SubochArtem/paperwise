import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import type { CounterpartyDocument, CounterpartyIn, CounterpartyOut } from '@/api/generated/model'
import { stubApi } from '@/test/api'
import { renderApp } from '@/test/render'

const ID = '00000000-0000-0000-0000-0000000000c1'

function makeCounterparty(overrides: Partial<CounterpartyOut> = {}): CounterpartyOut {
  return {
    id: ID,
    name: 'Paper Yard LLC',
    tax_id: '190000001',
    aliases: ['Paper Yard'],
    created_at: '2026-11-01T00:00:00Z',
    updated_at: '2026-11-01T00:00:00Z',
    ...overrides,
  }
}

const approvedDocument: CounterpartyDocument = {
  document_id: '00000000-0000-0000-0000-000000000001',
  filename: 'invoice-7.pdf',
  invoice_number: 'INV-7',
  issue_date: '2026-11-30',
  gross_total: '150.00',
  currency: 'BYN',
  approved_by: 'system',
  approved_at: '2026-12-01T10:00:00Z',
}

function bodyOf(init: RequestInit): unknown {
  return typeof init.body === 'string' ? JSON.parse(init.body) : undefined
}

describe('Counterparties registry', () => {
  it('lists counterparties and searches through the URL', async () => {
    const fetchMock = stubApi((url) => {
      if (url.pathname !== '/api/counterparties') return undefined
      const q = url.searchParams.get('q')
      const items = q ? [] : [makeCounterparty()]
      return Response.json({ items, total: items.length })
    })
    const { router } = renderApp('/counterparties')

    const row = (await screen.findByRole('link', { name: 'Paper Yard LLC' })).closest('tr')
    expect(row).not.toBeNull()
    expect(within(row as HTMLElement).getByText('190000001')).toBeInTheDocument()
    expect(within(row as HTMLElement).getByText('Paper Yard')).toBeInTheDocument()

    await userEvent.type(screen.getByRole('searchbox'), 'zzz')

    expect(await screen.findByText('Nothing found.')).toBeInTheDocument()
    expect(router.state.location.search).toEqual({ q: 'zzz' })
    expect(fetchMock.mock.calls.some(([input]) => input.includes('q=zzz'))).toBe(true)
  })

  it('creates a counterparty and opens it', async () => {
    const created: CounterpartyIn[] = []
    stubApi((url, init) => {
      if (url.pathname === '/api/counterparties' && init.method === 'POST') {
        created.push(bodyOf(init) as CounterpartyIn)
        return Response.json(makeCounterparty({ name: 'Acme', aliases: [] }), { status: 201 })
      }
      if (url.pathname === '/api/counterparties') return Response.json({ items: [], total: 0 })
      if (url.pathname === `/api/counterparties/${ID}`) {
        return Response.json(makeCounterparty({ name: 'Acme', aliases: [] }))
      }
      if (url.pathname === `/api/counterparties/${ID}/documents`) {
        return Response.json({ items: [], total: 0 })
      }
      return undefined
    })
    const { router } = renderApp('/counterparties/new')

    await userEvent.type(await screen.findByLabelText('Name'), ' Acme ')
    await userEvent.type(screen.getByLabelText('Tax ID'), '190000001')
    await userEvent.click(screen.getByRole('button', { name: 'Create' }))

    await waitFor(() => {
      expect(router.state.location.pathname).toBe(`/counterparties/${ID}`)
    })
    expect(created).toEqual([{ name: 'Acme', tax_id: '190000001', aliases: [] }])
    expect(await screen.findByRole('heading', { name: 'Acme' })).toBeInTheDocument()
  })
})

describe('Counterparty page', () => {
  function stubCounterparty(update?: (body: CounterpartyIn) => Response) {
    return stubApi((url, init) => {
      if (url.pathname === `/api/counterparties/${ID}` && init.method === 'PUT' && update) {
        return update(bodyOf(init) as CounterpartyIn)
      }
      if (url.pathname === `/api/counterparties/${ID}` && init.method === 'DELETE') {
        return new Response(null, { status: 204 })
      }
      if (url.pathname === `/api/counterparties/${ID}`) return Response.json(makeCounterparty())
      if (url.pathname === `/api/counterparties/${ID}/documents`) {
        return Response.json({
          items: [approvedDocument, { ...approvedDocument, document_id: 'd2', approved_by: 'u1' }],
          total: 2,
        })
      }
      if (url.pathname === '/api/counterparties') return Response.json({ items: [], total: 0 })
      return undefined
    })
  }

  it('shows approved documents', async () => {
    stubCounterparty()
    renderApp(`/counterparties/${ID}`)

    expect(await screen.findByRole('heading', { name: 'Paper Yard LLC' })).toBeInTheDocument()
    const link = await screen.findAllByRole('link', { name: 'invoice-7.pdf' })
    expect(link[0]).toHaveAttribute('href', `/api/documents/${approvedDocument.document_id}/file`)
    expect(screen.getAllByText('150.00 BYN')).toHaveLength(2)
    expect(screen.getByText(/automatically/)).toBeInTheDocument()
    expect(screen.getByText(/after review/)).toBeInTheDocument()
  })

  it('saves edits and shows a taken tax ID', async () => {
    const sent: CounterpartyIn[] = []
    let taken = true
    stubCounterparty((body) => {
      sent.push(body)
      if (taken) return Response.json({ detail: 'taken' }, { status: 409 })
      return Response.json(makeCounterparty({ ...body, tax_id: body.tax_id ?? null }))
    })
    renderApp(`/counterparties/${ID}`)

    const aliases = await screen.findByLabelText('Aliases')
    await userEvent.type(aliases, '{enter}PY Ltd')
    await userEvent.click(screen.getByRole('button', { name: 'Save' }))

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'A counterparty with this tax ID already exists.',
    )
    expect(sent[0]).toEqual({
      name: 'Paper Yard LLC',
      tax_id: '190000001',
      aliases: ['Paper Yard', 'PY Ltd'],
    })

    taken = false
    await userEvent.clear(screen.getByLabelText('Tax ID'))
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Save' }))

    expect(await screen.findByRole('status')).toHaveTextContent('Saved')
    expect(sent[1]?.tax_id).toBeNull()
  })

  it('deletes after confirmation and returns to the registry', async () => {
    const fetchMock = stubCounterparty()
    const confirm = vi.spyOn(window, 'confirm').mockReturnValue(true)
    const { router } = renderApp(`/counterparties/${ID}`)

    await userEvent.click(await screen.findByRole('button', { name: 'Delete' }))

    await waitFor(() => {
      expect(router.state.location.pathname).toBe('/counterparties')
    })
    expect(confirm).toHaveBeenCalled()
    expect(fetchMock.mock.calls.some(([, init]) => init?.method === 'DELETE')).toBe(true)
  })

  it('shows not found', async () => {
    stubApi((url) =>
      url.pathname === `/api/counterparties/${ID}`
        ? Response.json({ detail: 'Counterparty not found' }, { status: 404 })
        : undefined,
    )
    renderApp(`/counterparties/${ID}`)

    expect(await screen.findByText('Counterparty not found.')).toBeInTheDocument()
  })
})
