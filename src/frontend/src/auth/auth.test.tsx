import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { safeRedirect } from '@/auth/session'
import { documentList, meResponse, stubApi, testUser } from '@/test/api'
import { renderApp } from '@/test/render'

describe('auth', () => {
  it('sends a guest to the login page and back to the requested page after login', async () => {
    let loggedIn = false
    const fetchMock = stubApi((url, init) => {
      if (url.pathname === '/api/auth/me') return meResponse(loggedIn ? testUser : null)
      if (url.pathname === '/api/auth/login') {
        const { password } = JSON.parse(init.body as string) as { password: string }
        if (password !== 'secret') return Response.json({}, { status: 401 })
        loggedIn = true
        return Response.json(testUser)
      }
      if (url.pathname === '/api/documents') return documentList([])
      return undefined
    })
    const { router } = renderApp('/documents?page=2')

    await userEvent.type(await screen.findByLabelText('Email'), testUser.email)
    await userEvent.type(screen.getByLabelText('Password'), 'wrong')
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Wrong email or password')

    await userEvent.clear(screen.getByLabelText('Password'))
    await userEvent.type(screen.getByLabelText('Password'), 'secret')
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }))

    expect(await screen.findByRole('heading', { name: 'Documents' })).toBeInTheDocument()
    expect(router.state.location.href).toBe('/documents?page=2')
    expect(screen.getByText(testUser.email)).toBeInTheDocument()
    const documentCalls = fetchMock.mock.calls.filter(([input]) =>
      input.startsWith('/api/documents'),
    )
    expect(documentCalls.length).toBeGreaterThan(0)
  })

  it('logs out and returns to the login page', async () => {
    stubApi((url, init) => {
      if (url.pathname === '/api/auth/logout' && init.method === 'POST') {
        return new Response(null, { status: 204 })
      }
      if (url.pathname === '/api/documents') return documentList([])
      return undefined
    })
    renderApp('/')

    await userEvent.click(await screen.findByRole('button', { name: 'Sign out' }))

    expect(await screen.findByRole('button', { name: 'Sign in' })).toBeInTheDocument()
  })

  it('returns to the login page when the session expires', async () => {
    let sessionAlive = true
    stubApi((url) => {
      if (url.pathname === '/api/auth/me') return meResponse(sessionAlive ? testUser : null)
      if (url.pathname === '/api/documents') {
        return sessionAlive ? documentList([]) : Response.json({}, { status: 401 })
      }
      return undefined
    })
    const { router } = renderApp('/')
    expect(await screen.findByRole('heading', { name: 'Inbox' })).toBeInTheDocument()

    sessionAlive = false
    await router.navigate({ to: '/documents' })

    expect(await screen.findByRole('button', { name: 'Sign in' })).toBeInTheDocument()
    await waitFor(() => {
      expect(router.state.location.pathname).toBe('/login')
    })
  })

  it('accepts only same-origin redirect targets', () => {
    expect(safeRedirect('/documents?page=2')).toBe('/documents?page=2')
    expect(safeRedirect('//evil.example')).toBe('/')
    expect(safeRedirect('https://evil.example')).toBe('/')
    expect(safeRedirect(undefined)).toBe('/')
  })
})
