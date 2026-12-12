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
