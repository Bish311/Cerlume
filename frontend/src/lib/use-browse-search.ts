import { useState } from 'react'
import { useSearch } from '../api/search'
import type { FilterField, SearchFilters } from '../api/types'

interface Query {
  text: string
  image: File | undefined
  filters: SearchFilters
  cleared: FilterField[]
}

const EMPTY_QUERY: Query = { text: '', image: undefined, filters: {}, cleared: [] }

export function useBrowseSearch() {
  const search = useSearch()
  const [query, setQuery] = useState<Query>(EMPTY_QUERY)

  function run(next: Query) {
    setQuery(next)
    if (!next.text.trim() && !next.image) {
      search.reset()
      return
    }
    search.mutate({
      text: next.text.trim(),
      image: next.image,
      filters: next.filters,
      cleared: next.cleared,
    })
  }

  function setText(text: string) {
    setQuery({ ...query, text })
  }

  function submit() {
    run({ ...query, cleared: [] })
  }

  function setImage(image: File | undefined) {
    run({ ...query, image, cleared: [] })
  }

  function setFilter(field: FilterField, value: string) {
    run({ ...query, filters: { ...query.filters, [field]: value || null } })
  }

  function removeChip(field: FilterField) {
    run({
      ...query,
      filters: { ...query.filters, [field]: null },
      cleared: [...query.cleared, field],
    })
  }

  function reset() {
    setQuery(EMPTY_QUERY)
    search.reset()
  }

  return { search, query, setText, submit, setImage, setFilter, removeChip, reset }
}
