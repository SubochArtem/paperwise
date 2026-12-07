import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { mockPrefersDark } from '@/test/media'
import { renderApp, stubHealth } from '@/test/render'
import { THEME_STORAGE_KEY } from './theme'

const isDark = () => document.documentElement.classList.contains('dark')

describe('theme', () => {
  it('follows the system preference by default', async () => {
    mockPrefersDark(true)
    stubHealth()

    renderApp()

    await screen.findByText('API: online')
    expect(isDark()).toBe(true)
  })

  it('applies the stored theme', async () => {
    localStorage.setItem(THEME_STORAGE_KEY, 'dark')
    stubHealth()

    renderApp()

    await screen.findByText('API: online')
    expect(isDark()).toBe(true)
  })

  it('switches to dark from the menu and persists the choice', async () => {
    stubHealth()
    renderApp()
    expect(isDark()).toBe(false)

    await userEvent.click(await screen.findByRole('button', { name: 'Theme' }))
    await userEvent.click(await screen.findByRole('menuitemradio', { name: 'Dark' }))

    expect(isDark()).toBe(true)
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe('dark')
  })

  it('forgets the stored theme when switching back to system', async () => {
    localStorage.setItem(THEME_STORAGE_KEY, 'dark')
    stubHealth()
    renderApp()

    await userEvent.click(await screen.findByRole('button', { name: 'Theme' }))
    await userEvent.click(await screen.findByRole('menuitemradio', { name: 'System' }))

    expect(isDark()).toBe(false)
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBeNull()
  })
})
