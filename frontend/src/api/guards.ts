import type { AnalyticsSummary, Product, ProductPage, SearchHit, SearchResponse } from './types'

type Guard<T> = (value: unknown) => value is T

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

function isArrayOf<T>(value: unknown, guard: Guard<T>): value is T[] {
  return Array.isArray(value) && value.every(guard)
}

function isNullableString(value: unknown): boolean {
  return value === null || typeof value === 'string'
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
    ['brand', 'category', 'colour', 'description', 'details', 'material', 'shape', 'style'].every(
      (key) => isNullableString(value[key]),
    )
  )
}

export function isProductPage(value: unknown): value is ProductPage {
  return isRecord(value) && typeof value.total === 'number' && isArrayOf(value.items, isProduct)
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

const isCostRow = (v: unknown): v is SummaryRow =>
  isRecord(v) && typeof v.day === 'string' && typeof v.task === 'string' && typeof v.cost_microusd === 'number'
const isCountRow = (v: unknown): v is CountRow =>
  isRecord(v) && typeof v.day === 'string' && typeof v.count === 'number'
const isQueryRow = (v: unknown): v is QueryRow =>
  isRecord(v) && typeof v.query_text === 'string' && typeof v.count === 'number'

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
