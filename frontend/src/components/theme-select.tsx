import { useEffect, useState } from 'react'
import { isThemeChoice, readTheme, saveTheme, showTheme, THEME_KEY } from '../lib/theme'
import { FIELD_CLASS } from '../lib/ui-classes'

export function ThemeSelect() {
  const [choice, setChoice] = useState(readTheme)

  useEffect(() => {
    function follow(event: StorageEvent) {
      if (event.key === THEME_KEY || event.key === null) {
        const stored = readTheme()
        showTheme(stored)
        setChoice(stored)
      }
    }
    window.addEventListener('storage', follow)
    return () => {
      window.removeEventListener('storage', follow)
    }
  }, [])

  return (
    <label className="flex flex-col gap-1 text-sm text-muted">
      <span>Theme</span>
      <select
        value={choice}
        onChange={(event) => {
          const picked = event.target.value
          if (isThemeChoice(picked)) {
            saveTheme(picked)
            setChoice(picked)
          }
        }}
        className={FIELD_CLASS}
      >
        <option value="system">System</option>
        <option value="light">Light</option>
        <option value="dark">Dark</option>
      </select>
    </label>
  )
}
