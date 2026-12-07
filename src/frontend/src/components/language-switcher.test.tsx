import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { LANGUAGE_STORAGE_KEY } from '@/i18n'
import { renderApp, stubHealth } from '@/test/render'

describe('language switcher', () => {
  it('switches the interface to Russian and remembers the choice', async () => {
    stubHealth()
    renderApp()

    await userEvent.click(await screen.findByRole('button', { name: 'Language' }))
    await userEvent.click(await screen.findByRole('menuitemradio', { name: 'Русский' }))

    expect(await screen.findByRole('heading', { name: 'Входящие' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Документы' })).toBeInTheDocument()
    expect(document.documentElement.lang).toBe('ru')
    expect(localStorage.getItem(LANGUAGE_STORAGE_KEY)).toBe('ru')
  })
})
