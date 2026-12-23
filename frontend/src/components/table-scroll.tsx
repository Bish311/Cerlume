import type { FocusEvent, ReactNode } from 'react'
import { revealOnKeyboardFocus } from '../lib/reveal'

function reveal(event: FocusEvent<HTMLDivElement>) {
  if (event.target !== event.currentTarget) {
    revealOnKeyboardFocus(event.target)
  }
}

export function TableScroll({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div
      role="region"
      aria-label={label}
      tabIndex={0}
      onFocus={reveal}
      className="-m-1 scroll-px-1 overflow-x-auto p-1"
    >
      {children}
    </div>
  )
}
