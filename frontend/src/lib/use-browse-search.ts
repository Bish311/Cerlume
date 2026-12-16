import { useState } from 'react'
import { useSearch } from '../api/search'
import { imageSizeProblem } from './image-limit'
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
  const [imageError, setImageError] = useState<string | null>(null)
  const [query, setQuery] = useState<Query>(EMPTY_QUERY)
  const [submitted, setSubmitted] = useState<Query | undefined>(undefined)

  function closeSignIn() {
    setSignInNeeded(false)
  }

  function send(next: Query) {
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
    setImageError(null)
    setSubmitted(query)
    send(query)
  }

  function setImage(image: File | undefined) {
    const problem = image ? imageSizeProblem(image) : null
    setImageError(problem)
    if (!problem) {
      setQuery({ ...query, image })
    }
  }

  function refilter(filters: SearchFilters, cleared: FilterField[]) {
    const sameText = !submitted || query.text === submitted.text
    setQuery({ ...query, filters, cleared: sameText ? cleared : query.cleared })
    if (submitted) {
      const next = { ...submitted, filters, cleared }
      setImageError(null)
      setSubmitted(next)
      send(next)
    }
  }

  function setFilter(field: VocabField, value: string) {
    refilter({ ...query.filters, [field]: value || null }, submitted?.cleared ?? query.cleared)
  }

  function removeChip(field: FilterField) {
    const base = submitted?.cleared ?? query.cleared
    refilter({ ...query.filters, [field]: null }, [...base, field])
  }

  function reset() {
    setQuery(EMPTY_QUERY)
    setSubmitted(undefined)
    setImageError(null)
    search.reset()
  }

  return { search, query, imageError, signInNeeded, closeSignIn, setText, submit, setImage, setFilter, removeChip, reset }
}
