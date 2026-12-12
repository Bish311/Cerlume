import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { applyTheme, readTheme, THEME_KEY } from './theme'

afterEach(() => {
  vi.restoreAllMocks()
})

beforeEach(() => {
  localStorage.clear()
  document.documentElement.removeAttribute('data-theme')
})

describe('theme', () => {
  it('defaults to dark', () => {
    expect(readTheme()).toBe('dark')
  })

  it('ignores an unknown stored value', () => {
    localStorage.setItem(THEME_KEY, 'sepia')
    expect(readTheme()).toBe('dark')
  })

  it('stores the choice and marks the document', () => {
    applyTheme('light')
    expect(localStorage.getItem(THEME_KEY)).toBe('light')
    expect(document.documentElement.dataset.theme).toBe('light')
    expect(readTheme()).toBe('light')
  })

  it('falls back to dark when storage is blocked', () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new DOMException('blocked', 'SecurityError')
    })
    expect(readTheme()).toBe('dark')
  })

  it('still marks the document when storage cannot be written', () => {
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new DOMException('blocked', 'SecurityError')
    })
    applyTheme('light')
    expect(document.documentElement.dataset.theme).toBe('light')
  })
})
