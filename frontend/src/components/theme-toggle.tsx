import { useState } from 'react'
import { applyTheme, readTheme } from '../lib/theme'

export function ThemeToggle() {
  const [theme, setTheme] = useState(readTheme)
  const next = theme === 'dark' ? 'light' : 'dark'
  return (
    <button
      type="button"
      onClick={() => {
        applyTheme(next)
        setTheme(next)
      }}
      className="rounded-chip border border-line px-3 py-1 text-sm text-muted"
    >
      Switch to {next} theme
    </button>
  )
}
