import type { Chip } from '../lib/filter-chips'
import { Icon } from './icon'

interface FilterChipsProps {
  chips: Chip[]
  onRemove: (field: Chip['field']) => void
}

const ITEM_CLASS =
  'inline-flex min-h-11 max-w-full items-center gap-2 rounded-control border bg-butter px-3 text-left font-semibold text-fg sm:min-h-9'

export function FilterChips({ chips, onRemove }: FilterChipsProps) {
  if (chips.length === 0) {
    return null
  }
  return (
    <div role="group" className="flex min-w-0 grow basis-48 flex-wrap items-center gap-2" aria-label="Applied filters">
      <span>Showing</span>
      {chips.map((chip) => (
        <button
          key={chip.field}
          type="button"
          onClick={(event) => {
            if (event.detail < 2) {
              onRemove(chip.field)
            }
          }}
          aria-label={`Remove filter ${chip.label}${chip.relaxed ? ' (optional)' : ''}`}
          className={`${ITEM_CLASS} ${chip.relaxed ? 'border-dashed border-muted' : 'border-transparent'}`}
        >
          {chip.field === 'colour' && chip.label !== 'other' && (
            <span aria-hidden="true" data-colour={chip.label} className="size-4 shrink-0 rounded-full border border-muted" />
          )}
          {chip.label}
          {chip.relaxed ? ' (optional)' : ''}
          <Icon name="close" />
        </button>
      ))}
    </div>
  )
}
