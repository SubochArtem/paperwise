import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { stubApi } from '@/test/api'
import { renderApp } from '@/test/render'

describe('Extraction settings', () => {
  it('turns supplier memory off', async () => {
    let enabled = true
    const sent: unknown[] = []
    stubApi((url, init) => {
      if (url.pathname !== '/api/extraction/settings') return undefined
      if (init.method === 'PUT') {
        const body = JSON.parse(typeof init.body === 'string' ? init.body : '{}') as {
          supplier_memory: boolean
        }
        sent.push(body)
        enabled = body.supplier_memory
        return Response.json(body)
      }
      return Response.json({ supplier_memory: enabled })
    })
    renderApp('/settings')

    const checkbox = await screen.findByRole('checkbox', { name: /Supplier memory/ })
    expect(checkbox).toBeChecked()
    await userEvent.click(checkbox)

    expect(sent).toEqual([{ supplier_memory: false }])
    expect(await screen.findByRole('checkbox', { name: /Supplier memory/ })).not.toBeChecked()
  })
})
