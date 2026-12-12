export const THEME_KEY = 'cerlume-theme'
const DEFAULT_THEME: Theme = 'dark'

export type Theme = 'dark' | 'light'

function isTheme(value: string | null): value is Theme {
  return value === 'dark' || value === 'light'
}

export function readTheme(): Theme {
  try {
    const stored = localStorage.getItem(THEME_KEY)
    return isTheme(stored) ? stored : DEFAULT_THEME
  } catch (error) {
    if (error instanceof DOMException) {
      return DEFAULT_THEME
    }
    throw error
  }
}

export function applyTheme(theme: Theme): void {
  try {
    localStorage.setItem(THEME_KEY, theme)
  } catch (error) {
    if (!(error instanceof DOMException)) {
      throw error
    }
  }
  document.documentElement.dataset.theme = theme
}
