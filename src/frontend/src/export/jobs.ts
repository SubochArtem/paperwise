import type { listExportsResponse } from '@/api/generated/export/export'
import { JobStatus } from '@/api/generated/model'

export const jobStatuses = Object.values(JobStatus)

export function hasPendingJobs(response: listExportsResponse | undefined): boolean {
  return response?.status === 200 && response.data.items.some((job) => job.status === 'pending')
}
