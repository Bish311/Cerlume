import { beforeEach, describe, expect, it } from 'vitest'
import { applyTheme, readTheme, THEME_KEY } from './theme'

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
})
