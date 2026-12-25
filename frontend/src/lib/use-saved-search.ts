import { useEffect, useState } from 'react'
import { EMPTY_QUERY, loadSaved, save, type Query } from './browse-storage'
import { useSearchRun } from './use-search-run'

export function useSavedSearch() {
  const [loaded] = useState(loadSaved)
  const open = loaded?.owner ? undefined : loaded
  const [held, setHeld] = useState(loaded?.owner ? loaded : undefined)
  const [owner, setOwner] = useState(loaded?.owner)
  const [query, setQuery] = useState<Query>(open?.query ?? EMPTY_QUERY)
  const [submitted, setSubmitted] = useState<Query | undefined>(open?.submitted)
  const run = useSearchRun(open?.response)
  const { response } = run

  useEffect(() => {
    if (!held) {
      save({ query, submitted, response, owner })
    }
  }, [query, submitted, response, owner, held])

  function claim(userId: string | undefined) {
    setOwner(userId)
    setHeld(undefined)
    if (held && held.owner === userId && query === EMPTY_QUERY && !submitted) {
      setQuery(held.query)
      setSubmitted(held.submitted)
      run.restore(held.response)
    }
  }

  function drop() {
    setHeld(undefined)
    run.drop()
  }

  return { ...run, drop, query, setQuery, submitted, setSubmitted, restoring: !!held, claim }
}
