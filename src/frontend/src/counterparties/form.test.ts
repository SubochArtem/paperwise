import { describe, expect, it } from 'vitest'
import { ApiError } from '@/api/client'
import { saveErrorOf, toCounterpartyIn } from '@/counterparties/form'

describe('toCounterpartyIn', () => {
  it('trims values, drops blank and repeated aliases, sends a blank tax ID as null', () => {
    expect(toCounterpartyIn('  Acme ', '  ', ' Acme Ltd\n\nACME\n Acme Ltd ')).toEqual({
      name: 'Acme',
      tax_id: null,
      aliases: ['Acme Ltd', 'ACME'],
    })
  })
})

describe('saveErrorOf', () => {
  it('maps API statuses to messages', () => {
    expect(saveErrorOf(new ApiError(409, {}))).toBe('taxIdTaken')
    expect(saveErrorOf(new ApiError(422, {}))).toBe('invalid')
    expect(saveErrorOf(new Error('network'))).toBe('failed')
  })
})
