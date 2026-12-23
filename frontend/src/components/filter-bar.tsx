import type { SearchFilters } from '../api/types'
import { spaced } from '../lib/filter-chips'
import { FIELD_CLASS } from '../lib/ui-classes'
import { VOCAB, VOCAB_FIELDS, type VocabField } from '../lib/vocab'

interface FilterBarProps {
  filters: SearchFilters
  onChange: (field: VocabField, value: string) => void
}

export function FilterBar({ filters, onChange }: FilterBarProps) {
  return (
    <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
      {VOCAB_FIELDS.map((field) => (
        <label key={field} className="flex min-w-0 flex-col gap-1 text-sm text-muted">
          <span className="capitalize">{field}</span>
          <select
            value={filters[field] ?? ''}
            onChange={(event) => {
              onChange(field, event.target.value)
            }}
            className={FIELD_CLASS}
          >
            <option value="">Any</option>
            {VOCAB[field].map((option) => (
              <option key={option} value={option}>
                {spaced(option)}
              </option>
            ))}
          </select>
        </label>
      ))}
    </div>
  )
}
