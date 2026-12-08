import { ApiError } from '@/api/client'
import { getDownloadApprovedInvoicesUrl } from '@/api/generated/export/export'
import type { DownloadApprovedInvoicesParams } from '@/api/generated/model'

export type DownloadKind = 'xlsx' | 'csv-invoices' | 'csv-lines'

export const downloadKinds: DownloadKind[] = ['xlsx', 'csv-invoices', 'csv-lines']

// Local calendar dates (YYYY-MM-DD, both inclusive) → an approval time range in the user's zone.
export function downloadParams(
  kind: DownloadKind,
  from: string,
  to: string,
  timeZone = Intl.DateTimeFormat().resolvedOptions().timeZone,
): DownloadApprovedInvoicesParams {
  return {
    format: kind === 'xlsx' ? 'xlsx' : 'csv',
    rows: kind === 'csv-lines' ? 'lines' : undefined,
    approved_from: from ? startOfDay(from, 0) : undefined,
    approved_before: to ? startOfDay(to, 1) : undefined,
    tz: timeZone,
  }
}

function startOfDay(value: string, addDays: number): string {
  const [year = 0, month = 1, day = 1] = value.split('-').map(Number)
  return new Date(year, month - 1, day + addDays).toISOString()
}

export function filenameFrom(disposition: string | null): string | undefined {
  return disposition?.match(/filename="([^"]+)"/)?.[1]
}

// Not apiFetch: it reads the body as text, which would corrupt the binary file.
export async function downloadApprovedInvoices(
  params: DownloadApprovedInvoicesParams,
): Promise<void> {
  const response = await fetch(getDownloadApprovedInvoicesUrl(params), { credentials: 'include' })
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => undefined)
    throw new ApiError(response.status, body)
  }
  const url = URL.createObjectURL(await response.blob())
  const link = document.createElement('a')
  link.href = url
  link.download = filenameFrom(response.headers.get('content-disposition')) ?? 'paperwise-export'
  link.click()
  // Revoking right after click() can cancel the download in some browsers.
  setTimeout(() => {
    URL.revokeObjectURL(url)
  }, 1000)
}
