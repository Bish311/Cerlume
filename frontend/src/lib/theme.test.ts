import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { readTheme, saveTheme, showTheme, THEME_KEY } from './theme'

function blockStorage(method: 'getItem' | 'setItem') {
  vi.spyOn(Storage.prototype, method).mockImplementation(() => {
    throw new DOMException('blocked', 'SecurityError')
  })
}

afterEach(() => {
  vi.restoreAllMocks()
})

beforeEach(() => {
  localStorage.clear()
  document.documentElement.removeAttribute('data-theme')
})

describe('theme', () => {
  it('follows the system when nothing is stored', () => {
    expect(readTheme()).toBe('system')
  })

  it('follows the system for an unknown stored value', () => {
    localStorage.setItem(THEME_KEY, 'sepia')
    expect(readTheme()).toBe('system')
  })

  it('follows the system when storage is blocked', () => {
    blockStorage('getItem')
    expect(readTheme()).toBe('system')
  })

  it('ignores the choice stored under the old key', () => {
    expect(THEME_KEY).toBe('cerlume-theme-choice')
    localStorage.setItem('cerlume-theme', 'dark')
    expect(readTheme()).toBe('system')
  })

  it('shows a choice without storing it', () => {
    showTheme('dark')
    expect(document.documentElement.dataset.theme).toBe('dark')
    expect(localStorage.length).toBe(0)
  })

  it('removes the mark for the system choice', () => {
    showTheme('dark')
    showTheme('system')
    expect(document.documentElement.hasAttribute('data-theme')).toBe(false)
  })

  it('stores the choice and marks the document', () => {
    saveTheme('light')
    expect(localStorage.getItem(THEME_KEY)).toBe('light')
    expect(document.documentElement.dataset.theme).toBe('light')
    expect(readTheme()).toBe('light')
  })

  it('still marks the document when storage cannot be written', () => {
    blockStorage('setItem')
    saveTheme('light')
    expect(document.documentElement.dataset.theme).toBe('light')
  })
})
