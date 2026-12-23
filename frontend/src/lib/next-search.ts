import type { Query } from './browse-storage'

export function nextSearch(query: Query, last: Query | undefined): Query {
  const empty = !query.text.trim() && !query.image
  const changed = !!last && (query.text.trim() !== last.text.trim() || (!last.imageLost && query.image !== last.image))
  return empty || changed ? { ...query, filters: {}, cleared: [] } : query
}
