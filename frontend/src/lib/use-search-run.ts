import { useRef, useState } from 'react'
import { useSearch } from '../api/search'
import { withFilter } from './filter-chips'
import type { FilterField, SearchResponse } from '../api/types'
import type { Query } from './browse-storage'

export function useSearchRun(saved: SearchResponse | undefined) {
  const search = useSearch()
  const [restored, setRestored] = useState(saved)
  const [readout, setReadout] = useState(saved)
  const chosen = useRef(new Map<FilterField, string | null>())

  function answered(response: SearchResponse) {
    let shown = response
    for (const [field, value] of chosen.current) {
      shown = withFilter(shown, field, value)
    }
    setReadout(shown)
  }

  function drop() {
    chosen.current.clear()
    setRestored(undefined)
    setReadout(undefined)
    search.reset()
  }

  function send(next: Query) {
    chosen.current.clear()
    setRestored(undefined)
    if (!next.text.trim() && !next.image) {
      drop()
      return
    }
    const input = { text: next.text.trim(), image: next.image, filters: next.filters, cleared: next.cleared }
    search.mutate(input, { onSuccess: answered })
  }

  function adjust(field: FilterField, value: string | null) {
    chosen.current.set(field, value)
    setReadout((current) => current && withFilter(current, field, value))
  }

  function forget() {
    setReadout(undefined)
  }

  function restore(kept: SearchResponse | undefined) {
    setRestored(kept)
    setReadout(kept)
  }

  return { restore, search, response: search.data ?? restored, readout, send, adjust, forget, drop }
}
