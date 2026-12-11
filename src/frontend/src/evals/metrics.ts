import type { EvalResultOut, EvalRunDetail, RunSummary } from '@/api/generated/model'
import { formatCost } from '@/dashboard/format'

export type MetricKind = 'percent' | 'count' | 'cost' | 'ms'

export type MetricKey =
  | 'doc_type_accuracy'
  | 'field_accuracy'
  | 'exact_match_rate'
  | 'stp_rate'
  | 'unsafe_auto'
  | 'issue_recall'
  | 'failed'
  | 'cost_per_document'
  | 'latency_ms_mean'
  | 'latency_ms_p95'

export interface Metric {
  key: MetricKey
  kind: MetricKind
  better: 'higher' | 'lower'
}

export const metrics: readonly Metric[] = [
  { key: 'doc_type_accuracy', kind: 'percent', better: 'higher' },
  { key: 'field_accuracy', kind: 'percent', better: 'higher' },
  { key: 'exact_match_rate', kind: 'percent', better: 'higher' },
  { key: 'stp_rate', kind: 'percent', better: 'higher' },
  { key: 'unsafe_auto', kind: 'count', better: 'lower' },
  { key: 'issue_recall', kind: 'percent', better: 'higher' },
  { key: 'failed', kind: 'count', better: 'lower' },
  { key: 'cost_per_document', kind: 'cost', better: 'lower' },
  { key: 'latency_ms_mean', kind: 'ms', better: 'lower' },
  { key: 'latency_ms_p95', kind: 'ms', better: 'lower' },
]

export function metricValue(summary: RunSummary, metric: Metric): number | null {
  const value = summary[metric.key]
  if (value === null) return null
  return typeof value === 'object' ? null : Number(value)
}

export function formatRate(rate: number | null, language: string): string {
  if (rate === null) return '—'
  return new Intl.NumberFormat(language, { style: 'percent', maximumFractionDigits: 1 }).format(
    rate,
  )
}

export function formatMs(ms: number | null, language: string): string {
  if (ms === null) return '—'
  return new Intl.NumberFormat(language, {
    style: 'unit',
    unit: 'millisecond',
    unitDisplay: 'short',
    maximumFractionDigits: 0,
  }).format(ms)
}

export function formatMetric(value: number | null, kind: MetricKind, language: string): string {
  if (value === null) return '—'
  switch (kind) {
    case 'percent':
      return formatRate(value, language)
    case 'count':
      return new Intl.NumberFormat(language).format(value)
    case 'cost':
      return formatCost(String(value), language)
    case 'ms':
      return formatMs(value, language)
  }
}

// Percent deltas are percentage points.
export function formatDelta(delta: number, kind: MetricKind, language: string): string {
  const sign = delta > 0 ? '+' : delta < 0 ? '−' : ''
  const abs = Math.abs(delta)
  const text =
    kind === 'percent'
      ? `${new Intl.NumberFormat(language, { maximumFractionDigits: 1 }).format(abs * 100)} pp`
      : formatMetric(abs, kind, language)
  return `${sign}${text}`
}

export type Verdict = 'better' | 'worse' | 'same'

export function verdict(delta: number, better: Metric['better']): Verdict {
  if (Math.abs(delta) < 1e-9) return 'same'
  return delta > 0 === (better === 'higher') ? 'better' : 'worse'
}

export function datasetName(dataset: string): string {
  return dataset.split('/').filter(Boolean).at(-1) ?? dataset
}

export function hasProblem(result: EvalResultOut): boolean {
  return (
    !result.exact_match ||
    result.error !== null ||
    result.missed_issues.length > 0 ||
    result.unexpected_issues.length > 0 ||
    result.decision !== result.expected_decision
  )
}

export interface Change {
  sampleId: string
  fromErrors: number
  toErrors: number
}

// Samples present in both runs whose number of wrong fields changed.
export function changedSamples(base: EvalRunDetail, other: EvalRunDetail): Change[] {
  const before = new Map(base.results.map((r) => [r.sample_id, r]))
  const changes: Change[] = []
  for (const result of other.results) {
    const prev = before.get(result.sample_id)
    if (!prev) continue
    const fromErrors = prev.field_errors.length
    const toErrors = result.field_errors.length
    if (fromErrors !== toErrors) changes.push({ sampleId: result.sample_id, fromErrors, toErrors })
  }
  return changes
}
