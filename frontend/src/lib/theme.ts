export const THEME_KEY = 'cerlume-theme-choice'

export type ThemeChoice = 'system' | 'light' | 'dark'

export function isThemeChoice(value: string | null): value is ThemeChoice {
  return value === 'system' || value === 'light' || value === 'dark'
}

export function readTheme(): ThemeChoice {
  try {
    const stored = localStorage.getItem(THEME_KEY)
    return isThemeChoice(stored) ? stored : 'system'
  } catch (error) {
    if (error instanceof DOMException) {
      return 'system'
    }
    throw error
  }
}

export function showTheme(choice: ThemeChoice): void {
  if (choice === 'system') {
    delete document.documentElement.dataset.theme
    return
  }
  document.documentElement.dataset.theme = choice
}

export function saveTheme(choice: ThemeChoice): void {
  try {
    localStorage.setItem(THEME_KEY, choice)
  } catch (error) {
    if (!(error instanceof DOMException)) {
      throw error
    }
  }
  showTheme(choice)
}
