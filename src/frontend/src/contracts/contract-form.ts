import type {
  ContractInput,
  ContractOutput,
  ContractParty,
  PenaltyOutput,
  RiskFlag,
} from '@/api/generated/model'

export const contractPartyFields = ['role', 'name', 'tax_id', 'address', 'bank_account'] as const
export const contractTextFields = [
  'number',
  'signed_date',
  'subject',
  'currency',
  'total_amount',
  'vat_rate',
  'start_date',
  'end_date',
  'prepayment_percent',
  'payment_due_days',
  'payment_terms',
  'jurisdiction',
  'termination_notice_days',
] as const
export const contractChoices = {
  kind: ['supply', 'services', 'work', 'lease', 'other'],
  amount_includes_vat: ['true', 'false'],
  auto_renewal: ['true', 'false'],
  unilateral_termination: ['none', 'supplier', 'customer', 'both'],
} as const

export type ContractPartyField = (typeof contractPartyFields)[number]
export type ContractTextField = (typeof contractTextFields)[number]
export type ContractChoiceField = keyof typeof contractChoices
export type ContractPartyForm = Record<ContractPartyField, string>
export type ContractSide = 'supplier' | 'customer'

export const dateFields = new Set<string>(['signed_date', 'start_date', 'end_date'])
const intFields = new Set<string>(['payment_due_days', 'termination_notice_days'])
const choiceFields = Object.keys(contractChoices) as ContractChoiceField[]

// Penalties and risk flags are shown, not edited: they are kept as extracted.
export type ContractForm = Record<ContractTextField | ContractChoiceField, string> & {
  supplier: ContractPartyForm
  customer: ContractPartyForm
  penalties: PenaltyOutput[]
  risk_flags: RiskFlag[]
}

export function toContractForm(contract: ContractOutput | null | undefined): ContractForm {
  const source = contract ?? {}
  return {
    ...mapFields(contractTextFields, (f) => {
      const value = source[f]
      return value === null || value === undefined ? '' : String(value)
    }),
    ...mapFields(choiceFields, (f) => {
      const value = source[f]
      return value === null || value === undefined ? '' : String(value)
    }),
    supplier: toPartyForm(source.supplier),
    customer: toPartyForm(source.customer),
    penalties: source.penalties ?? [],
    risk_flags: source.risk_flags ?? [],
  }
}

// Blank strings become null; malformed numbers are sent as typed so the backend reports them.
export function toContractInput(form: ContractForm): ContractInput {
  const text = mapFields(contractTextFields, (f) => {
    const value = orNull(form[f])
    if (value !== null && intFields.has(f) && /^\d+$/.test(value.trim())) {
      return Number(value)
    }
    return value
  })
  return {
    ...(text as unknown as ContractInput),
    kind: (orNull(form.kind) as ContractInput['kind']) ?? null,
    amount_includes_vat: toBool(form.amount_includes_vat),
    auto_renewal: toBool(form.auto_renewal),
    unilateral_termination:
      (orNull(form.unilateral_termination) as ContractInput['unilateral_termination']) ?? null,
    supplier: toParty(form.supplier),
    customer: toParty(form.customer),
    penalties: form.penalties,
    risk_flags: form.risk_flags,
  }
}

export function contractFieldValue(form: ContractForm, path: string): string | undefined {
  const [head, tail] = path.split('.')
  if (head === 'supplier' || head === 'customer') {
    return tail ? form[head][tail as ContractPartyField] : undefined
  }
  const value = (form as unknown as Record<string, unknown>)[path]
  return typeof value === 'string' ? value : undefined
}

export function isContractFieldChanged(
  original: ContractForm,
  form: ContractForm,
  path: string,
): boolean {
  return (
    (contractFieldValue(original, path) ?? '').trim() !==
    (contractFieldValue(form, path) ?? '').trim()
  )
}

// FastAPI 422 `loc`: ["body", "contract", "supplier", "tax_id"] → "supplier.tax_id".
export function contractPathFromLoc(loc: readonly (string | number)[]): string | null {
  if (loc[0] !== 'body' || loc[1] !== 'contract') return null
  return loc
    .slice(2)
    .reduce<string>(
      (path, part) =>
        typeof part === 'number' ? `${path}[${String(part)}]` : path ? `${path}.${part}` : part,
      '',
    )
}

export function contractFieldId(path: string): string {
  return `contract-field-${path}`
}

function toPartyForm(party: ContractParty | undefined): ContractPartyForm {
  return mapFields(contractPartyFields, (f) => party?.[f] ?? '')
}

function toParty(party: ContractPartyForm): ContractParty {
  return mapFields(contractPartyFields, (f) => orNull(party[f]))
}

function toBool(value: string): boolean | null {
  return value === 'true' ? true : value === 'false' ? false : null
}

function orNull(value: string): string | null {
  return value.trim() === '' ? null : value
}

function mapFields<K extends string, V>(keys: readonly K[], value: (key: K) => V): Record<K, V> {
  return Object.fromEntries(keys.map((k) => [k, value(k)])) as Record<K, V>
}
