import { describe, expect, it } from 'vitest'
import type { ExportTargetOut } from '@/api/generated/model'
import { initialValues, toExportTargetIn, withEnabled } from '@/export/form'

const target: ExportTargetOut = {
  id: '00000000-0000-0000-0000-0000000000e1',
  name: 'ERP',
  enabled: true,
  config: { kind: 'webhook', url: 'https://erp.example.com/hook', has_secret: true },
  created_at: '2026-12-01T00:00:00Z',
  updated_at: '2026-12-01T00:00:00Z',
}

describe('toExportTargetIn', () => {
  it('omits a blank secret so the stored one is kept', () => {
    const body = toExportTargetIn({ ...initialValues(target), name: ' ERP 2 ' })
    expect(body).toEqual({
      name: 'ERP 2',
      enabled: true,
      config: { kind: 'webhook', url: 'https://erp.example.com/hook' },
    })
    expect('secret' in body.config).toBe(false)
  })

  it('sends a typed secret and null to remove it', () => {
    expect(toExportTargetIn({ ...initialValues(target), secret: ' s3cret ' }).config.secret).toBe(
      's3cret',
    )
    expect(
      toExportTargetIn({ ...initialValues(target), secret: 'ignored', removeSecret: true }).config
        .secret,
    ).toBeNull()
  })
})

describe('withEnabled', () => {
  it('resends the target without touching the secret', () => {
    expect(withEnabled(target, false)).toEqual({
      name: 'ERP',
      enabled: false,
      config: { kind: 'webhook', url: 'https://erp.example.com/hook' },
    })
  })
})
