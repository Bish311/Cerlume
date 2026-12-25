import type {
  DepartmentList,
  DepartmentShelf,
  Product,
  ProductPage,
  SearchHit,
  SearchResponse,
  WaitlistEntry,
} from './types'

type Guard<T> = (value: unknown) => value is T

export function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

export function isArrayOf<T>(value: unknown, guard: Guard<T>): value is T[] {
  if (!Array.isArray(value)) return false
  for (const item of value) {
    if (!guard(item)) return false
  }
  return true
}

function isNullableString(value: unknown): boolean {
  return value === null || typeof value === 'string'
}

const TEXT_KEYS = ['brand', 'category', 'colour', 'description', 'details', 'material', 'shape', 'style']

function hasNullableTextFields(value: Record<string, unknown>): boolean {
  for (const key of TEXT_KEYS) {
    if (!isNullableString(value[key])) return false
  }
  return true
}

export function isProduct(value: unknown): value is Product {
  return (
    isRecord(value) &&
    typeof value.id === 'string' &&
    typeof value.title === 'string' &&
    typeof value.image_url === 'string' &&
    typeof value.card_image_url === 'string' &&
    typeof value.price_cents === 'number' &&
    typeof value.inventory_count === 'number' &&
    typeof value.created_at === 'string' &&
    typeof value.updated_at === 'string' &&
    hasNullableTextFields(value)
  )
}

export function isProductPage(value: unknown): value is ProductPage {
  return isRecord(value) && typeof value.total === 'number' && isArrayOf(value.items, isProduct)
}

function isDepartmentShelf(value: unknown): value is DepartmentShelf {
  return (
    isRecord(value) &&
    typeof value.slug === 'string' &&
    typeof value.name === 'string' &&
    isProduct(value.cover) &&
    isArrayOf(value.items, isProduct)
  )
}

export function isDepartmentList(value: unknown): value is DepartmentList {
  return isRecord(value) && isArrayOf(value.departments, isDepartmentShelf)
}

function isSearchHit(value: unknown): value is SearchHit {
  return isRecord(value) && typeof value.score === 'number' && isProduct(value.product)
}

export function isSearchResponse(value: unknown): value is SearchResponse {
  return (
    isRecord(value) &&
    typeof value.trace_id === 'string' &&
    isRecord(value.parsed) &&
    isArrayOf(value.relaxed, (item): item is string => typeof item === 'string') &&
    isArrayOf(value.hits, isSearchHit)
  )
}

export function isWaitlistEntry(value: unknown): value is WaitlistEntry {
  return (
    isRecord(value) &&
    typeof value.id === 'string' &&
    typeof value.email === 'string' &&
    typeof value.created_at === 'string'
  )
}
