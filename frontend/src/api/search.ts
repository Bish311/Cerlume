import { useMutation } from '@tanstack/react-query'
import { apiFetch } from './client'
import { isSearchResponse } from './guards'
import type { FilterField, SearchFilters, SearchResponse } from './types'

export interface SearchInput {
  text?: string
  image?: File
  filters: SearchFilters
  cleared?: FilterField[]
  sessionId?: string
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
  if (input.sessionId) {
    form.set('session_id', input.sessionId)
  }
  return form
}

export function searchProducts(input: SearchInput): Promise<SearchResponse> {
  return apiFetch('/api/search', { method: 'POST', body: buildSearchForm(input) }, isSearchResponse)
}

export function useSearch() {
  return useMutation({ mutationFn: searchProducts })
}
