import type { TFunction } from 'i18next'
import type { ContractIssueOut } from '@/api/generated/model'

export function contractIssueText(t: TFunction, issue: ContractIssueOut): string {
  const p = issue.params
  if (issue.rule === 'missing_field') {
    return t('contracts.rule.missing_field', { field: contractFieldLabel(t, p.field ?? '') })
  }
  if (issue.rule === 'risk_flag') {
    const category = t(`contracts.risk.${p.category ?? 'other'}`, {
      defaultValue: p.category ?? '',
    })
    return p.note ? `${category}: ${p.note}` : category
  }
  return t(`contracts.rule.${issue.rule}`, { ...p, defaultValue: issue.message })
}

export function contractFieldLabel(t: TFunction, path: string): string {
  const [head, tail] = path.split('.')
  if ((head === 'supplier' || head === 'customer') && tail) {
    return `${t(`contracts.sections.${head}`)} · ${t(`contracts.fields.party.${tail}`, { defaultValue: tail })}`
  }
  return t(`contracts.fields.${path}`, { defaultValue: path })
}
