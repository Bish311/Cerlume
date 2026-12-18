import { useEffect, useState } from 'react'
import { useSearch } from '../api/search'
import { EMPTY_QUERY, loadSaved, save } from './browse-storage'
import { imageSizeProblem } from './image-limit'
import { isSignInRequired } from './quota'
import type { FilterField, SearchFilters, SearchResponse } from '../api/types'
import type { Query } from './browse-storage'
import type { VocabField } from './vocab'

export function useBrowseSearch() {
  const [saved] = useState(loadSaved)
  const [signInNeeded, setSignInNeeded] = useState(false)
  const search = useSearch((error) => {
    setSignInNeeded(isSignInRequired(error))
  })
  const [imageError, setImageError] = useState<string | null>(null)
  const [query, setQuery] = useState<Query>(saved?.query ?? EMPTY_QUERY)
  const [submitted, setSubmitted] = useState<Query | undefined>(saved?.submitted)
  const [restored, setRestored] = useState<SearchResponse | undefined>(saved?.response)
  const [offset, setOffset] = useState(saved?.offset ?? 0)
  const response = search.data ?? restored

  useEffect(() => {
    save({ query, submitted, response, offset })
  }, [query, submitted, response, offset])

  function closeSignIn() {
    setSignInNeeded(false)
  }

  function send(next: Query) {
    setRestored(undefined)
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
      // a restored image search has lost its image: with no text there is nothing to rerun
      if (next.text.trim() || next.image) {
        send(next)
      }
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
    setRestored(undefined)
    search.reset()
  }

  return { search: { ...search, data: response, isIdle: search.isIdle && !restored }, offset, setOffset, query, imageError, signInNeeded, closeSignIn, setText, submit, setImage, setFilter, removeChip, reset }
}
