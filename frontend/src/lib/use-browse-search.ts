import { useEffect, useState } from 'react'
import { EMPTY_QUERY, loadSaved, save } from './browse-storage'
import { imageProblem } from './image-limit'
import { isSignInRequired } from './quota'
import { useSearchRun } from './use-search-run'
import type { FilterField } from '../api/types'
import type { Query } from './browse-storage'
import type { VocabField } from './vocab'

const IMAGE_LOST_HINT = 'Add the image again to apply filters'

export function useBrowseSearch() {
  const [saved] = useState(loadSaved)
  const [dismissed, setDismissed] = useState<Error | null>(null)
  const [imageError, setImageError] = useState<string | null>(null)
  const [query, setQuery] = useState<Query>(saved?.query ?? EMPTY_QUERY)
  const [submitted, setSubmitted] = useState<Query | undefined>(saved?.submitted)
  const { search, response, readout, send, adjust, forget, drop } = useSearchRun(saved?.response)

  useEffect(() => {
    save({ query, submitted, response })
  }, [query, submitted, response])

  function closeSignIn() {
    setDismissed(search.error)
  }

  function setText(text: string) {
    const cleared = text === query.text ? query.cleared : []
    setQuery({ ...query, text, cleared })
  }

  function submit() {
    setImageError(null)
    setSubmitted(query)
    forget()
    send(query)
  }

  function setImage(image: File | undefined) {
    const problem = image ? imageProblem(image) : null
    setImageError(problem)
    if (!problem) {
      setQuery({ ...query, image })
    }
  }

  function refilter(field: FilterField, value: string | null, cleared: FilterField[]) {
    const filters = { ...query.filters, [field]: value }
    const sameText = !submitted || query.text === submitted.text
    setQuery({ ...query, filters, cleared: sameText ? cleared : query.cleared })
    if (submitted) {
      setImageError(null)
      if (submitted.imageLost && !submitted.text.trim()) {
        // nothing to rerun: keep submitted and the response as the pair they were saved as
        setImageError(IMAGE_LOST_HINT)
        return
      }
      const next = { ...submitted, filters, cleared, imageLost: false }
      setSubmitted(next)
      adjust(field, value)
      send(next)
      if (submitted.imageLost) {
        setImageError(IMAGE_LOST_HINT)
      }
    }
  }

  function setFilter(field: VocabField, value: string) {
    refilter(field, value || null, submitted?.cleared ?? query.cleared)
  }

  function removeChip(field: FilterField) {
    const base = submitted?.cleared ?? query.cleared
    refilter(field, null, [...base, field])
  }

  function reset() {
    setQuery(EMPTY_QUERY)
    setSubmitted(undefined)
    setImageError(null)
    drop()
  }

  return { search: { ...search, data: response, isIdle: search.isIdle && !response }, readout, query, submitted, imageError, signInNeeded: isSignInRequired(search.error) && search.error !== dismissed, closeSignIn, setText, submit, setImage, setFilter, removeChip, reset }
}
