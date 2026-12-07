import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, apiFetch } from './client'

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'content-type': 'application/json' },
  })
}

describe('apiFetch', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('returns data, status and headers for a successful response', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ status: 'ok' }))
    vi.stubGlobal('fetch', fetchMock)

    const result = await apiFetch<{ data: unknown; status: number }>('/api/health', {
      method: 'GET',
    })

    expect(result.data).toEqual({ status: 'ok' })
    expect(result.status).toBe(200)
    expect(fetchMock).toHaveBeenCalledWith('/api/health', {
      credentials: 'include',
      method: 'GET',
    })
  })

  it('throws ApiError with the parsed body for a non-2xx response', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse({ detail: 'missing' }, 404)))

    const error: unknown = await apiFetch('/api/missing').catch((e: unknown) => e)

    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({ status: 404, body: { detail: 'missing' } })
  })

  it('returns undefined data for an empty body', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(null, { status: 204 })))

    const result = await apiFetch<{ data: unknown }>('/api/empty')

    expect(result.data).toBeUndefined()
  })
})
