import { isRecord, isSearchResponse } from '../api/guards'
import type { FilterField, SearchFilters, SearchResponse } from '../api/types'

export interface Query {
  text: string
  image: File | undefined
  filters: SearchFilters
  cleared: FilterField[]
  imageLost?: boolean
}

export const EMPTY_QUERY: Query = { text: '', image: undefined, filters: {}, cleared: [] }

export interface Saved {
  query: Query
  submitted: Query | undefined
  response: SearchResponse | undefined
  offset: number
}

const STORAGE_KEY = 'cerlume.browse'
const STORAGE_VERSION = 1

// a File cannot go in sessionStorage: it survives in-app navigation only, not a reload
let keptImages: { query?: File; submitted?: File } = {}

function isSavedQuery(value: unknown): value is Omit<Query, 'image' | 'imageLost'> & { hadImage?: unknown } {
  return (
    isRecord(value) &&
    typeof value.text === 'string' &&
    isRecord(value.filters) &&
    Array.isArray(value.cleared)
  )
}

export function clearSaved() {
  keptImages = {}
  try {
    sessionStorage.removeItem(STORAGE_KEY)
  } catch {
    // storage blocked: nothing was saved
  }
}

function strip({ text, filters, cleared }: Query) {
  return { text, filters, cleared }
}

export function loadSaved(): Saved | undefined {
  try {
    const data: unknown = JSON.parse(sessionStorage.getItem(STORAGE_KEY) ?? 'null')
    if (!isRecord(data) || data.v !== STORAGE_VERSION) {
      return undefined
    }
    const { query, submitted, response, offset } = data
    const valid =
      isSavedQuery(query) &&
      (submitted === undefined || isSavedQuery(submitted)) &&
      (response === undefined || isSearchResponse(response)) &&
      typeof offset === 'number' &&
      Number.isInteger(offset) &&
      offset >= 0
    if (!valid) {
      return undefined
    }
    return {
      query: { ...query, image: keptImages.query },
      submitted: submitted && {
        ...submitted,
        image: keptImages.submitted,
        imageLost: submitted.hadImage === true && !keptImages.submitted,
      },
      response,
      offset,
    }
  } catch {
    return undefined
  }
}

export function save({ query, submitted, response, offset }: Saved) {
  keptImages = { query: query.image, submitted: submitted?.image }
  try {
    if (query === EMPTY_QUERY && !submitted && !response && offset === 0) {
      sessionStorage.removeItem(STORAGE_KEY)
      return
    }
    const kept = response && submitted ? { ...strip(submitted), hadImage: !!submitted.image || !!submitted.imageLost } : undefined
    const body = { v: STORAGE_VERSION, query: strip(query), submitted: kept, response, offset }
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify(body))
  } catch {
    // storage full or blocked: browsing still works, just without restore
  }
}
