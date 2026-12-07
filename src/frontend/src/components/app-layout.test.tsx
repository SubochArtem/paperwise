import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { renderApp } from '@/test/render'

function stubHealth(response: Response) {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(response))
}

describe('app layout', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('shows API online when the health check succeeds', async () => {
    stubHealth(
      new Response(JSON.stringify({ status: 'ok' }), {
        headers: { 'content-type': 'application/json' },
      }),
    )

    renderApp()

    expect(await screen.findByText('API: online')).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Inbox' })).toBeInTheDocument()
  })

  it('shows API offline when the health check fails', async () => {
    stubHealth(new Response('boom', { status: 500 }))

    renderApp()

    expect(await screen.findByText('API: offline')).toBeInTheDocument()
  })

  it('navigates between screens from the sidebar', async () => {
    stubHealth(new Response(JSON.stringify({ status: 'ok' })))
    renderApp()

    await userEvent.click(await screen.findByRole('link', { name: 'Documents' }))

    expect(await screen.findByRole('heading', { name: 'Documents' })).toBeInTheDocument()
  })
})
