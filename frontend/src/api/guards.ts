import type {
  AnalyticsSummary,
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

type SummaryRow = AnalyticsSummary['cost_per_day'][number]
type CountRow = AnalyticsSummary['searches_per_day'][number]
type QueryRow = AnalyticsSummary['top_zero_result_queries'][number]

function isCostRow(v: unknown): v is SummaryRow {
  return (
    isRecord(v) && typeof v.day === 'string' && typeof v.task === 'string' && typeof v.cost_microusd === 'number'
  )
}

function isCountRow(v: unknown): v is CountRow {
  return isRecord(v) && typeof v.day === 'string' && typeof v.count === 'number'
}

function isQueryRow(v: unknown): v is QueryRow {
  return isRecord(v) && typeof v.query_text === 'string' && typeof v.count === 'number'
}

export function isAnalyticsSummary(value: unknown): value is AnalyticsSummary {
  return (
    isRecord(value) &&
    typeof value.latency_p50_ms === 'number' &&
    typeof value.latency_p95_ms === 'number' &&
    typeof value.zero_result_rate === 'number' &&
    isArrayOf(value.cost_per_day, isCostRow) &&
    isArrayOf(value.searches_per_day, isCountRow) &&
    isArrayOf(value.top_zero_result_queries, isQueryRow)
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
