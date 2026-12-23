import { createContext, useContext } from 'react'
import type { useBrowseSearch } from './use-browse-search'

export const BrowseContext = createContext<ReturnType<typeof useBrowseSearch> | null>(null)

export function useBrowse(): ReturnType<typeof useBrowseSearch> {
  const browse = useContext(BrowseContext)
  if (!browse) {
    throw new Error('useBrowse needs a BrowseProvider above it')
  }
  return browse
}
