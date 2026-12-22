import { useState } from 'react'
import { useSearch } from '../api/search'
import { withFilter } from './filter-chips'
import type { FilterField, SearchResponse } from '../api/types'
import type { Query } from './browse-storage'

export function useSearchRun(saved: SearchResponse | undefined) {
  const search = useSearch()
  const [restored, setRestored] = useState(saved)
  const [readout, setReadout] = useState(saved)

  function drop() {
    setRestored(undefined)
    setReadout(undefined)
    search.reset()
  }

  function send(next: Query) {
    setRestored(undefined)
    if (!next.text.trim() && !next.image) {
      drop()
      return
    }
    const input = { text: next.text.trim(), image: next.image, filters: next.filters, cleared: next.cleared }
    search.mutate(input, { onSuccess: setReadout })
  }

  function adjust(field: FilterField, value: string | null) {
    setReadout((current) => current && withFilter(current, field, value))
  }

  function forget() {
    setReadout(undefined)
  }

  return { search, response: search.data ?? restored, readout, send, adjust, forget, drop }
}
