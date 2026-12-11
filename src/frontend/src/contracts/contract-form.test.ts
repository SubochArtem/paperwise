import { describe, expect, it } from 'vitest'
import type { ContractOutput } from '@/api/generated/model'
import {
  contractPathFromLoc,
  isContractFieldChanged,
  toContractForm,
  toContractInput,
} from '@/contracts/contract-form'

const contract: ContractOutput = {
  number: '17/2026',
  kind: 'services',
  supplier: { role: 'Исполнитель', name: 'ООО «Вектор»', tax_id: '7707083893' },
  total_amount: '1200000.00',
  amount_includes_vat: true,
  auto_renewal: false,
  payment_due_days: 10,
  penalties: [{ payer: 'customer', rate_percent: '0.1', period: 'day' }],
  risk_flags: [{ category: 'other', quote: 'Пункт 5.1' }],
}

describe('contract form', () => {
  it('round-trips values and keeps penalties and risk flags as extracted', () => {
    const form = toContractForm(contract)
    expect(form.amount_includes_vat).toBe('true')
    expect(form.auto_renewal).toBe('false')
    expect(form.payment_due_days).toBe('10')
    expect(form.customer.name).toBe('')

    const input = toContractInput({ ...form, subject: '  ', termination_notice_days: '30' })
    expect(input.number).toBe('17/2026')
    expect(input.subject).toBeNull()
    expect(input.amount_includes_vat).toBe(true)
    expect(input.auto_renewal).toBe(false)
    expect(input.unilateral_termination).toBeNull()
    expect(input.payment_due_days).toBe(10)
    expect(input.termination_notice_days).toBe(30)
    expect(input.customer?.name).toBeNull()
    expect(input.penalties).toEqual(contract.penalties)
    expect(input.risk_flags).toEqual(contract.risk_flags)
  })

  it('sends a malformed number as typed so the backend reports it', () => {
    const input = toContractInput({ ...toContractForm(contract), payment_due_days: '10 days' })
    expect(input.payment_due_days as unknown).toBe('10 days')
  })

  it('tracks changed fields, nested ones included', () => {
    const original = toContractForm(contract)
    const form = { ...original, supplier: { ...original.supplier, tax_id: '7743013901' } }
    expect(isContractFieldChanged(original, form, 'supplier.tax_id')).toBe(true)
    expect(isContractFieldChanged(original, form, 'number')).toBe(false)
  })

  it('maps 422 locations of the contract body to field paths', () => {
    expect(contractPathFromLoc(['body', 'contract', 'supplier', 'tax_id'])).toBe('supplier.tax_id')
    expect(contractPathFromLoc(['body', 'contract', 'penalties', 0, 'rate_percent'])).toBe(
      'penalties[0].rate_percent',
    )
    expect(contractPathFromLoc(['body', 'invoice', 'number'])).toBeNull()
  })
})
