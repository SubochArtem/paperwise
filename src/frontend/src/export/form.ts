import { ApiError } from '@/api/client'
import type { ExportTargetIn, ExportTargetOut, WebhookConfigIn } from '@/api/generated/model'

export interface TargetFormValues {
  name: string
  url: string
  enabled: boolean
  secret: string
  removeSecret: boolean
}

export function initialValues(target?: ExportTargetOut): TargetFormValues {
  return {
    name: target?.name ?? '',
    url: target?.config.url ?? '',
    enabled: target?.enabled ?? true,
    secret: '',
    removeSecret: false,
  }
}

// The API keeps the stored secret when `secret` is omitted and removes it on null.
export function toExportTargetIn(values: TargetFormValues): ExportTargetIn {
  const config: WebhookConfigIn = { kind: 'webhook', url: values.url.trim() }
  const secret = values.secret.trim()
  if (values.removeSecret) config.secret = null
  else if (secret) config.secret = secret
  return { name: values.name.trim(), enabled: values.enabled, config }
}

// Toggling `enabled` resends the stored target; the secret is omitted, so it is kept.
export function withEnabled(target: ExportTargetOut, enabled: boolean): ExportTargetIn {
  return {
    name: target.name,
    enabled,
    config: { kind: 'webhook', url: target.config.url },
  }
}

export type SaveError = 'invalid' | 'failed'

export function saveErrorOf(error: unknown): SaveError {
  return error instanceof ApiError && error.status === 422 ? 'invalid' : 'failed'
}

export type DeleteError = 'hasJobs' | 'failed'

export function deleteErrorOf(error: unknown): DeleteError {
  return error instanceof ApiError && error.status === 409 ? 'hasJobs' : 'failed'
}
