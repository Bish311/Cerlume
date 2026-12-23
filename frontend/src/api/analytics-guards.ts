import { isArrayOf, isRecord } from './guards'
import type { AnalyticsSummary } from './types'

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
