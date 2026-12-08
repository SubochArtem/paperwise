import { describe, expect, it } from 'vitest'
import { downloadParams, filenameFrom } from '@/export/download'

describe('downloadParams', () => {
  it('turns inclusive local dates into an approval time range', () => {
    const params = downloadParams('csv-lines', '2026-11-01', '2026-11-30', 'Europe/Minsk')

    expect(params).toEqual({
      format: 'csv',
      rows: 'lines',
      approved_from: new Date(2026, 10, 1).toISOString(),
      approved_before: new Date(2026, 11, 1).toISOString(),
      tz: 'Europe/Minsk',
    })
  })

  it('leaves open ends unbounded', () => {
    const params = downloadParams('xlsx', '', '', 'UTC')

    expect(params.format).toBe('xlsx')
    expect(params.rows).toBeUndefined()
    expect(params.approved_from).toBeUndefined()
    expect(params.approved_before).toBeUndefined()
  })
})

describe('filenameFrom', () => {
  it('reads the attachment filename', () => {
    expect(filenameFrom('attachment; filename="paperwise-1-invoices.xlsx"')).toBe(
      'paperwise-1-invoices.xlsx',
    )
    expect(filenameFrom(null)).toBeUndefined()
  })
})
