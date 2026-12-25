import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import html from '../../index.html?raw'
import { saveTheme, THEME_KEY } from './theme'

const page = new DOMParser().parseFromString(html, 'text/html')
const script = page.head.querySelector('script')

function runScript(): void {
  globalThis.eval(script?.textContent ?? '')
}

beforeEach(() => {
  localStorage.clear()
  document.documentElement.removeAttribute('data-theme')
})

afterEach(() => {
  vi.restoreAllMocks()
})

describe('theme script in index.html', () => {
  it('blocks the first paint from inside head', () => {
    expect(script).toBeTruthy()
    expect(script?.attributes).toHaveLength(0)
  })

  it.each(['light', 'dark'] as const)('applies the %s choice saved by the app', (choice) => {
    saveTheme(choice)
    document.documentElement.removeAttribute('data-theme')
    runScript()
    expect(document.documentElement.dataset.theme).toBe(choice)
  })

  it.each(['system', 'sepia', null])('leaves the page to the system for %s', (stored) => {
    if (stored !== null) {
      localStorage.setItem(THEME_KEY, stored)
    }
    runScript()
    expect(document.documentElement.hasAttribute('data-theme')).toBe(false)
  })

  it('does not break the page when storage is blocked', () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new DOMException('blocked', 'SecurityError')
    })
    expect(runScript).not.toThrow()
    expect(document.documentElement.hasAttribute('data-theme')).toBe(false)
  })
})
