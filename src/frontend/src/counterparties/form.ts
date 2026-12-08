import { ApiError } from '@/api/client'
import type { CounterpartyIn } from '@/api/generated/model'

export type SaveError = 'taxIdTaken' | 'invalid' | 'failed'

export function saveErrorOf(error: unknown): SaveError {
  if (error instanceof ApiError && error.status === 409) return 'taxIdTaken'
  if (error instanceof ApiError && error.status === 422) return 'invalid'
  return 'failed'
}

export function toCounterpartyIn(name: string, taxId: string, aliases: string): CounterpartyIn {
  return {
    name: name.trim(),
    tax_id: taxId.trim() || null,
    aliases: [
      ...new Set(
        aliases
          .split('\n')
          .map((a) => a.trim())
          .filter(Boolean),
      ),
    ],
  }
}
