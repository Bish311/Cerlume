const PRICE_FORMAT = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' })
const DATE_FORMAT = new Intl.DateTimeFormat('en-US', { dateStyle: 'medium', timeZone: 'UTC' })
const CENTS_PER_DOLLAR = 100

export function formatPrice(cents: number): string {
  return PRICE_FORMAT.format(cents / CENTS_PER_DOLLAR)
}

export function formatDate(iso: string): string {
  return DATE_FORMAT.format(new Date(iso))
}

const PRICE_INPUT = /^\d+(\.\d{1,2})?$/

export function parsePriceCents(text: string): number | null {
  const trimmed = text.trim()
  return PRICE_INPUT.test(trimmed) ? Math.round(Number(trimmed) * CENTS_PER_DOLLAR) : null
}

export function formatPriceInput(cents: number): string {
  return (cents / CENTS_PER_DOLLAR).toFixed(2)
}
