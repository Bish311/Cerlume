import type { Chip } from '../lib/filter-chips'

interface FilterChipsProps {
  chips: Chip[]
  onRemove: (field: Chip['field']) => void
}

export function FilterChips({ chips, onRemove }: FilterChipsProps) {
  if (chips.length === 0) {
    return null
  }
  return (
    <div role="group" className="flex flex-wrap items-center gap-2" aria-label="Applied filters">
      {chips.map((chip) => (
        <button
          key={chip.field}
          type="button"
          onClick={() => {
            onRemove(chip.field)
          }}
          aria-label={`Remove filter ${chip.label}${chip.relaxed ? ' (relaxed)' : ''}`}
          className={`rounded-chip border px-3 py-1 text-sm ${
            chip.relaxed ? 'border-dashed border-line text-muted' : 'border-accent text-fg'
          }`}
        >
          {chip.label}
          {chip.relaxed ? ' (relaxed)' : ''} <span aria-hidden="true">x</span>
        </button>
      ))}
    </div>
  )
}
