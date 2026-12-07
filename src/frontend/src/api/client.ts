export class ApiError extends Error {
  readonly status: number
  readonly body: unknown

  constructor(status: number, body: unknown) {
    super(`API request failed with status ${String(status)}`)
    this.name = 'ApiError'
    this.status = status
    this.body = body
  }
}

async function readBody(response: Response): Promise<unknown> {
  const text = await response.text()
  if (!text) return undefined
  const contentType = response.headers.get('content-type') ?? ''
  return contentType.includes('application/json') ? (JSON.parse(text) as unknown) : text
}

// Non-2xx responses throw so TanStack Query treats them as errors.
export async function apiFetch<T>(url: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(url, { credentials: 'include', ...options })
  const data = await readBody(response)
  if (!response.ok) throw new ApiError(response.status, data)
  return { data, status: response.status, headers: response.headers } as T
}
