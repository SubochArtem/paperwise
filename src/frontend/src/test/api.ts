import { vi } from 'vitest'
import type { CurrentUser, DocumentList, DocumentSummary } from '@/api/generated/model'

type Handler = (url: URL, init: RequestInit) => Response | undefined

export const testUser: CurrentUser = {
  id: '00000000-0000-0000-0000-0000000000aa',
  email: 'anna@example.com',
  role: 'reviewer',
}

// Every stub answers /api/auth/me with testUser unless the handler handles it first.
export function meResponse(user: CurrentUser | null = testUser): Response {
  return user
    ? Response.json(user)
    : Response.json({ detail: 'Not authenticated' }, { status: 401 })
}

// Routes fetch calls by method + path; unmatched requests fail loudly.
export function stubApi(handler: Handler) {
  const fetchMock = vi.fn((input: string, init: RequestInit = {}) => {
    const url = new URL(input, 'http://localhost')
    if (url.pathname === '/api/health') return Promise.resolve(Response.json({ status: 'ok' }))
    const response =
      handler(url, init) ?? (url.pathname === '/api/auth/me' ? meResponse() : undefined)
    if (!response) throw new Error(`Unexpected request: ${init.method ?? 'GET'} ${input}`)
    return Promise.resolve(response)
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

export function makeDocument(overrides: Partial<DocumentSummary> = {}): DocumentSummary {
  return {
    id: '00000000-0000-0000-0000-000000000001',
    filename: 'invoice.pdf',
    mime_type: 'application/pdf',
    size_bytes: 2048,
    page_count: null,
    doc_type: null,
    status: 'received',
    source: 'upload',
    created_at: '2026-12-01T10:00:00Z',
    updated_at: '2026-12-01T10:00:00Z',
    ...overrides,
  }
}

export function documentList(items: DocumentSummary[], total = items.length): Response {
  return Response.json({ items, total } satisfies DocumentList)
}
