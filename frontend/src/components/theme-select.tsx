import { useState } from 'react'
import { isThemeChoice, readTheme, saveTheme } from '../lib/theme'

export function ThemeSelect() {
  const [choice, setChoice] = useState(readTheme)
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
        className="rounded-card border border-line bg-surface px-2 py-1 text-fg"
      >
        <option value="system">System</option>
        <option value="light">Light</option>
        <option value="dark">Dark</option>
      </select>
    </label>
  )
}
