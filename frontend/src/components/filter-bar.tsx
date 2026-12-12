import type { SearchFilters } from '../api/types'
import { VOCAB, VOCAB_FIELDS, type VocabField } from '../lib/vocab'

interface FilterBarProps {
  filters: SearchFilters
  onChange: (field: VocabField, value: string) => void
}

export function FilterBar({ filters, onChange }: FilterBarProps) {
  return (
    <div className="flex flex-wrap gap-3">
      {VOCAB_FIELDS.map((field) => (
        <label key={field} className="flex flex-col gap-1 text-sm text-muted">
          <span className="capitalize">{field}</span>
          <select
            value={filters[field] ?? ''}
            onChange={(event) => {
              onChange(field, event.target.value)
            }}
            className="rounded-card border border-line bg-surface px-2 py-1 text-fg"
          >
            <option value="">Any</option>
            {VOCAB[field].map((option) => (
              <option key={option} value={option}>
                {option}
              </option>
            ))}
          </select>
        </label>
      ))}
    </div>
  )
}
