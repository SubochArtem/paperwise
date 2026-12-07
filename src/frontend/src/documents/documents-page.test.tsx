import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { documentList, makeDocument, stubApi } from '@/test/api'
import { renderApp } from '@/test/render'

describe('documents page', () => {
  it('filters by status and paginates via the URL', async () => {
    const requests: URL[] = []
    stubApi((url) => {
      if (url.pathname !== '/api/documents') return undefined
      requests.push(url)
      const offset = Number(url.searchParams.get('offset'))
      return documentList(
        [makeDocument({ id: String(offset), filename: `doc-${String(offset)}.pdf` })],
        60,
      )
    })
    renderApp('/documents')

    expect(await screen.findByText('1–1 of 60')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Previous' })).toBeDisabled()

    await userEvent.click(screen.getByRole('button', { name: 'Next' }))
    expect(await screen.findByText('doc-25.pdf')).toBeInTheDocument()
    expect(requests.at(-1)?.searchParams.get('offset')).toBe('25')

    await userEvent.click(screen.getByRole('button', { name: 'Needs review' }))
    await screen.findByText('doc-0.pdf')
    const last = requests.at(-1)
    expect(last?.searchParams.getAll('status')).toEqual(['needs_review'])
    expect(last?.searchParams.get('offset')).toBe('0')
    expect(screen.getByRole('button', { name: 'Needs review' })).toHaveAttribute(
      'aria-pressed',
      'true',
    )

    await userEvent.click(screen.getByRole('button', { name: 'Failed' }))
    await screen.findByRole('button', { name: 'Failed', pressed: true })
    expect(requests.at(-1)?.searchParams.getAll('status')).toEqual(['needs_review', 'failed'])

    await userEvent.click(screen.getByRole('button', { name: 'All' }))
    await screen.findByRole('button', { name: 'All', pressed: true })
    expect(requests.at(-1)?.searchParams.has('status')).toBe(false)
  })

  it('reads the filter from the URL and ignores unknown statuses', async () => {
    const requests: URL[] = []
    stubApi((url) => {
      if (url.pathname !== '/api/documents') return undefined
      requests.push(url)
      return documentList([])
    })
    renderApp('/documents?status=%5B%22failed%22%2C%22bogus%22%5D')

    expect(await screen.findByText('No documents yet.')).toBeInTheDocument()
    expect(requests[0]?.searchParams.getAll('status')).toEqual(['failed'])
  })
})
