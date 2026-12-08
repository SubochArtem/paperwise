import type { TFunction } from 'i18next'
import type { IssueOut } from '@/api/generated/model'
import {
  headerFields,
  lineFields,
  partyFields,
  totalFields,
  type HeaderField,
  type LineField,
  type PartyField,
  type TotalField,
} from '@/review/invoice-form'

function isOneOf<T extends string>(values: readonly T[], value: string | undefined): value is T {
  return values.includes(value as T)
}

export function fieldLabel(t: TFunction, path: string): string {
  const line = /^lines\[(\d+)\](?:\.(\w+))?$/.exec(path)
  if (line) {
    const label = t('review.fields.lineN', { n: Number(line[1]) + 1 })
    const field = line[2]
    return isOneOf<LineField>(lineFields, field)
      ? `${label} · ${t(`review.fields.line.${field}`)}`
      : label
  }
  const [head, tail] = path.split('.')
  if (head === 'supplier' || head === 'buyer') {
    const section = t(`review.sections.${head}`)
    return isOneOf<PartyField>(partyFields, tail)
      ? `${section} · ${t(`review.fields.party.${tail}`)}`
      : section
  }
  if (path === 'lines') return t('review.sections.lines')
  if (path === 'counterparty_id') return t('review.fields.counterparty_id')
  if (isOneOf<HeaderField | TotalField>([...headerFields, ...totalFields], path)) {
    return t(`review.fields.${path}`)
  }
  return path
}

export function issueText(t: TFunction, issue: IssueOut): string {
  const p = issue.params
  switch (issue.rule) {
    case 'missing_field':
      return issue.field_path === 'lines'
        ? t('review.rule.missing_lines')
        : t('review.rule.missing_field')
    case 'no_amount_limit':
      return p.currency
        ? t('review.rule.no_amount_limit', { currency: p.currency })
        : t('review.rule.unknown_currency')
    case 'unknown_counterparty':
      return t('review.rule.unknown_counterparty', { name: [p.name, p.tax_id].find(Boolean) })
    default:
      // Params differ per rule; the backend message is the fallback.
      return t(`review.rule.${issue.rule}`, { ...p, defaultValue: issue.message })
  }
}
