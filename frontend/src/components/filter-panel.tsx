import { useId, useRef, useState } from 'react'
import type { SearchFilters } from '../api/types'
import { buttonClass } from '../lib/ui-classes'
import { VOCAB_FIELDS, type VocabField } from '../lib/vocab'
import { FilterBar } from './filter-bar'

interface FilterPanelProps {
  filters: SearchFilters
  onChange: (field: VocabField, value: string) => void
}

export function FilterPanel({ filters, onChange }: FilterPanelProps) {
  const [open, setOpen] = useState(false)
  const button = useRef<HTMLButtonElement>(null)
  const id = useId()
  let count = 0
  for (const field of VOCAB_FIELDS) {
    if (filters[field]) {
      count += 1
    }
  }
  return (
    <>
      <button
        ref={button}
        type="button"
        aria-expanded={open}
        aria-controls={open ? id : undefined}
        onClick={() => {
          setOpen(!open)
        }}
        className={`ml-auto font-semibold max-sm:min-h-11 ${buttonClass('secondary', 'sm')}`}
      >
        {count > 0 ? `Filters (${String(count)})` : 'Filters'}
      </button>
      {open && (
        <div
          id={id}
          onKeyDown={(event) => {
            if (event.key === 'Escape') {
              setOpen(false)
              button.current?.focus()
            }
          }}
          className="w-full rounded-card bg-surface p-4"
        >
          <FilterBar filters={filters} onChange={onChange} />
        </div>
      )}
    </>
  )
}
