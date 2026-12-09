import { describe, expect, it } from 'vitest'
import { datasetName, formatDelta, verdict } from '@/evals/metrics'

describe('eval metrics', () => {
  it('shows percent deltas in percentage points', () => {
    expect(formatDelta(0.0123, 'percent', 'en')).toBe('+1.2 pp')
    expect(formatDelta(-0.5, 'percent', 'en')).toBe('−50 pp')
    expect(formatDelta(0, 'count', 'en')).toBe('0')
  })

  it('judges a change by the direction that is better', () => {
    expect(verdict(0.1, 'higher')).toBe('better')
    expect(verdict(-2, 'lower')).toBe('better')
    expect(verdict(3, 'lower')).toBe('worse')
    expect(verdict(0, 'higher')).toBe('same')
  })

  it('names a dataset by its last path segment', () => {
    expect(datasetName('../evals/data/generated/synthetic/')).toBe('synthetic')
  })
})
