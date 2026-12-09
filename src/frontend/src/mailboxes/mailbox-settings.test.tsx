import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import type { MailboxIn, MailboxOut } from '@/api/generated/model'
import { stubApi } from '@/test/api'
import { renderApp } from '@/test/render'

const MAILBOX_ID = '00000000-0000-0000-0000-0000000000a1'

function makeMailbox(overrides: Partial<MailboxOut> = {}): MailboxOut {
  return {
    id: MAILBOX_ID,
    name: 'Accounts payable',
    host: 'imap.example.com',
    port: 993,
    use_ssl: true,
    username: 'ap@example.com',
    folder: 'INBOX',
    enabled: true,
    last_polled_at: null,
    last_error: null,
    created_at: '2026-12-09T00:00:00Z',
    ...overrides,
  }
}

function bodyOf(init: RequestInit): MailboxIn {
  return JSON.parse(typeof init.body === 'string' ? init.body : '{}') as MailboxIn
}

describe('Mailbox settings', () => {
  it('adds a mailbox', async () => {
    const mailboxes: MailboxOut[] = []
    const sent: MailboxIn[] = []
    stubApi((url, init) => {
      if (url.pathname !== '/api/mailboxes') return undefined
      if (init.method === 'POST') {
        sent.push(bodyOf(init))
        mailboxes.push(makeMailbox())
        return Response.json(mailboxes[0], { status: 201 })
      }
      return Response.json(mailboxes)
    })
    renderApp('/settings')

    expect(await screen.findByText('No mailboxes yet.')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Add mailbox' }))
    await userEvent.type(screen.getByLabelText('Name'), 'Accounts payable')
    await userEvent.type(screen.getByLabelText('IMAP server'), 'imap.example.com')
    await userEvent.type(screen.getByLabelText('Username'), 'ap@example.com')
    await userEvent.type(screen.getByLabelText('Password'), 'secret')
    await userEvent.click(screen.getByRole('button', { name: 'Add' }))

    expect(await screen.findByText(/ap@example.com · imap.example.com:993 · INBOX/)).toBeVisible()
    expect(sent).toEqual([
      {
        name: 'Accounts payable',
        host: 'imap.example.com',
        port: 993,
        use_ssl: true,
        username: 'ap@example.com',
        folder: 'INBOX',
        enabled: true,
        password: 'secret',
      },
    ])
  })

  it('shows the last error and disables without sending the password', async () => {
    let mailbox = makeMailbox({ last_error: 'AUTHENTICATIONFAILED' })
    const updates: MailboxIn[] = []
    stubApi((url, init) => {
      if (url.pathname === '/api/mailboxes') return Response.json([mailbox])
      if (url.pathname !== `/api/mailboxes/${MAILBOX_ID}`) return undefined
      const body = bodyOf(init)
      updates.push(body)
      mailbox = { ...mailbox, enabled: body.enabled ?? true }
      return Response.json(mailbox)
    })
    renderApp('/settings')

    expect(await screen.findByText(/AUTHENTICATIONFAILED/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Disable' }))

    expect(await screen.findByRole('button', { name: 'Enable' })).toBeInTheDocument()
    expect(updates).toHaveLength(1)
    expect(updates[0]).toMatchObject({ enabled: false })
    expect(updates[0]).not.toHaveProperty('password')
  })
})
