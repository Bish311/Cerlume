import { useMutation } from '@tanstack/react-query'
import { optionalToken } from './auth'
import { apiFetch } from './client'
import { isSearchResponse } from './guards'
import type { FilterField, SearchFilters, SearchResponse } from './types'

export interface SearchInput {
  text?: string
  image?: File
  filters: SearchFilters
  cleared?: FilterField[]
}

export function buildSearchForm(input: SearchInput): FormData {
  const form = new FormData()
  if (input.text) {
    form.set('text', input.text)
  }
  if (input.image) {
    form.set('image', input.image)
  }
  form.set('filters', JSON.stringify(input.filters))
  form.set('cleared', JSON.stringify(input.cleared ?? []))
  return form
}

export async function searchProducts(input: SearchInput): Promise<SearchResponse> {
  const init = { method: 'POST', body: buildSearchForm(input) }
  return apiFetch('/api/search', init, isSearchResponse, await optionalToken())
}

export function useSearch(onError?: (error: Error) => void) {
  return useMutation({ mutationFn: searchProducts, onError })
}
