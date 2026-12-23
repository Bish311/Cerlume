const PRICE_FORMAT = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' })
const DATE_FORMAT = new Intl.DateTimeFormat('en-US', { dateStyle: 'medium', timeZone: 'UTC' })
const PERCENT_FORMAT = new Intl.NumberFormat('en-US', { style: 'percent', maximumFractionDigits: 1 })
const COST_FORMAT = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: 'USD',
  minimumFractionDigits: 4,
})
const CENTS_PER_DOLLAR = 100
const MICROUSD_PER_DOLLAR = 1_000_000

export function formatPrice(cents: number): string {
  return PRICE_FORMAT.format(cents / CENTS_PER_DOLLAR)
}

export function formatDate(iso: string): string {
  return DATE_FORMAT.format(new Date(iso))
}

export function formatPercent(ratio: number): string {
  return PERCENT_FORMAT.format(ratio)
}

export function formatMillis(ms: number): string {
  return `${String(ms)} ms`
}

export function formatMicroUsd(microusd: number): string {
  return COST_FORMAT.format(microusd / MICROUSD_PER_DOLLAR)
}

const PRICE_INPUT = /^\d+(\.\d{1,2})?$/

export function parsePriceCents(text: string): number | null {
  const trimmed = text.trim()
  return PRICE_INPUT.test(trimmed) ? Math.round(Number(trimmed) * CENTS_PER_DOLLAR) : null
}

export function formatPriceInput(cents: number): string {
  return (cents / CENTS_PER_DOLLAR).toFixed(2)
}

const REGEX_SYNTAX = /[.*+?^${}()|[\]\\]/g
const LEADING_SEPARATORS = /^(?:[\s,:|/®™\-–—]|\.(?!\p{N}))+/u
const READABLE = /[\p{L}\p{N}]/u

export function shortTitle(title: string, brand: string | null): string {
  if (!brand?.trim()) return title
  const literal = brand.replace(REGEX_SYNTAX, '\\$&')
  const found = new RegExp(`(?<![\\p{L}\\p{N}])${literal}(?![\\p{L}\\p{M}\\p{N}_'’]|[.\\-][\\p{L}\\p{N}])`, 'iu').exec(title)
  if (!found) return title
  if (found.index > 0 && !/\bbrand\b/i.test(title.slice(0, found.index))) return title
  const rest = title.slice(found.index + found[0].length).replace(LEADING_SEPARATORS, '')
  return READABLE.test(rest) ? rest : title
}

export function formatFound(count: number): string {
  return `${String(count)} ${count === 1 ? 'product' : 'products'} found`
}
