import { describe, expect, it } from 'vitest'
import { formatCost, formatDuration, formatPercent } from '@/dashboard/format'

describe('formatDuration', () => {
  it('picks a readable unit', () => {
    expect(formatDuration(7, 'en')).toBe('7 sec')
    expect(formatDuration(600, 'en')).toBe('10 min')
    expect(formatDuration(7200, 'en')).toBe('2 hr')
    expect(formatDuration(null, 'en')).toBe('—')
  })
})

describe('formatPercent', () => {
  it('rounds to whole percents', () => {
    expect(formatPercent(0.714, 'en')).toBe('71%')
    expect(formatPercent(null, 'en')).toBe('—')
  })
})

describe('formatCost', () => {
  it('keeps sub-cent precision', () => {
    expect(formatCost('0.0012', 'en')).toBe('$0.0012')
    expect(formatCost('0', 'en')).toBe('$0.00')
    expect(formatCost(null, 'en')).toBe('—')
  })
})
