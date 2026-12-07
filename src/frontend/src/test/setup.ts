import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach, beforeEach, vi } from 'vitest'
import i18n from '@/i18n'
import { FakeEventSource } from './event-source'
import { mockPrefersDark } from './media'

// jsdom gaps: scrolling (router), matchMedia (theme), pointer capture (Radix menus).
vi.spyOn(window, 'scrollTo').mockImplementation(() => undefined)
Element.prototype.scrollIntoView = () => undefined
Element.prototype.hasPointerCapture = () => false
Element.prototype.releasePointerCapture = () => undefined

beforeEach(async () => {
  mockPrefersDark(false)
  FakeEventSource.instances = []
  vi.stubGlobal('EventSource', FakeEventSource)
  await i18n.changeLanguage('en')
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  localStorage.clear()
  document.documentElement.className = ''
})
