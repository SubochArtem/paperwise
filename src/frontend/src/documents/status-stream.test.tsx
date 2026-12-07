import { act, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { documentList, makeDocument, stubApi } from '@/test/api'
import { FakeEventSource } from '@/test/event-source'
import { renderApp } from '@/test/render'

describe('document status stream', () => {
  it('opens one stream for the app', async () => {
    stubApi(() => documentList([]))
    renderApp()

    await screen.findByText('No documents yet.')
    expect(FakeEventSource.instances).toHaveLength(1)
    expect(FakeEventSource.latest().url).toBe('/api/documents/stream')
  })

  it('patches the status in place and refetches the list', async () => {
    const doc = makeDocument()
    let listCalls = 0
    stubApi((url) => {
      if (url.pathname !== '/api/documents') return undefined
      listCalls += 1
      return documentList([listCalls === 1 ? doc : { ...doc, status: 'needs_review' }])
    })
    renderApp()
    const row = (await screen.findByText('invoice.pdf')).closest('tr')
    if (!row) throw new Error('row not found')
    expect(within(row).getByText('Received')).toBeInTheDocument()

    act(() => {
      FakeEventSource.latest().emit('status', {
        document_id: doc.id,
        status: 'extracting',
        previous_status: 'received',
      })
    })

    expect(await within(row).findByText('Extracting')).toBeInTheDocument()
    await waitFor(() => {
      expect(within(row).getByText('Needs review')).toBeInTheDocument()
    })
    expect(listCalls).toBe(2)
  })

  it('reloads lists when the stream (re)connects', async () => {
    let listCalls = 0
    stubApi((url) => {
      if (url.pathname !== '/api/documents') return undefined
      listCalls += 1
      return documentList(listCalls === 1 ? [] : [makeDocument()])
    })
    renderApp()
    await screen.findByText('No documents yet.')

    act(() => {
      FakeEventSource.latest().emit('ready')
    })

    expect(await screen.findByText('invoice.pdf')).toBeInTheDocument()
  })
})
