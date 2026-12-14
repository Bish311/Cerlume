import { useState } from 'react'
import { useSearch } from '../api/search'
import { isSignInRequired } from './quota'
import type { FilterField, SearchFilters } from '../api/types'
import type { VocabField } from './vocab'

interface Query {
  text: string
  image: File | undefined
  filters: SearchFilters
  cleared: FilterField[]
}

const EMPTY_QUERY: Query = { text: '', image: undefined, filters: {}, cleared: [] }

export function useBrowseSearch() {
  const [signInNeeded, setSignInNeeded] = useState(false)
  const search = useSearch((error) => {
    setSignInNeeded(isSignInRequired(error))
  })
  const [query, setQuery] = useState<Query>(EMPTY_QUERY)

  function closeSignIn() {
    setSignInNeeded(false)
  }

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
    const cleared = text === query.text ? query.cleared : []
    setQuery({ ...query, text, cleared })
  }

  function submit() {
    run(query)
  }

  function setImage(image: File | undefined) {
    run({ ...query, image })
  }

  function setFilter(field: VocabField, value: string) {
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

  return { search, query, signInNeeded, closeSignIn, setText, submit, setImage, setFilter, removeChip, reset }
}
