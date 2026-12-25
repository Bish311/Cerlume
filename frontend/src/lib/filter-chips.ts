import type { FilterField, SearchFilters, SearchResponse } from '../api/types'
import { formatPrice } from './format'

export interface Chip {
  field: keyof SearchFilters
  label: string
  relaxed: boolean
}

const TEXT_FIELDS = ['category', 'colour', 'material', 'style', 'shape'] as const

export function spaced(value: string): string {
  return value.replaceAll('-', ' ')
}

function isRelaxed(field: string, relaxed: readonly string[]): boolean {
  return relaxed.includes(field)
}

export function withFilter(response: SearchResponse, field: FilterField, value: string | null): SearchResponse {
  const relaxed: SearchResponse['relaxed'] = []
  for (const name of response.relaxed) {
    if (name !== field) {
      relaxed.push(name)
    }
  }
  return { ...response, relaxed, parsed: { ...response.parsed, [field]: value } }
}

export function menuFilters(chosen: SearchFilters, understood: SearchFilters | undefined): SearchFilters {
  const shown = { ...understood }
  for (const field of TEXT_FIELDS) {
    shown[field] = chosen[field] === undefined ? shown[field] : chosen[field]
  }
  return shown
}

export function chipsFromResponse(parsed: SearchFilters, relaxed: readonly string[]): Chip[] {
  const chips: Chip[] = []
  for (const field of TEXT_FIELDS) {
    const value = parsed[field]
    if (value) {
      chips.push({ field, label: spaced(value), relaxed: isRelaxed(field, relaxed) })
    }
  }
  if (parsed.price_min_cents != null) {
    chips.push({
      field: 'price_min_cents',
      label: `over ${formatPrice(parsed.price_min_cents)}`,
      relaxed: false,
    })
  }
  if (parsed.price_max_cents != null) {
    chips.push({
      field: 'price_max_cents',
      label: `under ${formatPrice(parsed.price_max_cents)}`,
      relaxed: false,
    })
  }
  if (parsed.in_stock != null) {
    chips.push({
      field: 'in_stock',
      label: parsed.in_stock ? 'in stock' : 'out of stock',
      relaxed: false,
    })
  }
  return chips
}
