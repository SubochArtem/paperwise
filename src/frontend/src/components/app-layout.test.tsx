import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { renderApp, stubHealth } from '@/test/render'

describe('app layout', () => {
  it('shows API online when the health check succeeds', async () => {
    stubHealth()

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
    stubHealth()
    renderApp()

    await userEvent.click(await screen.findByRole('link', { name: 'Documents' }))

    expect(await screen.findByRole('heading', { name: 'Documents' })).toBeInTheDocument()
  })
})
