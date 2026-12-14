import { formatPrice } from './format'
import { quotaText } from './quota'
import type { ToolStatus } from './chat-events'

export type AnswerPart = { kind: 'text'; text: string } | { kind: 'product'; id: string }

const PRODUCT_REF = /\[\[product:([0-9a-f-]{36})\]\]/g
const RATE_LIMITED = 'You have sent too many messages. Please wait a little while and try again.'
const BUDGET_SPENT = 'The assistant is paused for today. Browse and search still work.'
const FRIENDLY_ERRORS: Record<string, string> = {
  rate_limited: RATE_LIMITED,
  budget_exceeded: BUDGET_SPENT,
}

function toolPhrase(status: ToolStatus): string {
  if (status.tool === 'search_products') {
    const cap =
      status.price_max_cents == null ? '' : ` under ${formatPrice(status.price_max_cents)}`
    return `Searching ${status.query ?? 'the catalogue'}${cap}…`
  }
  if (status.tool === 'get_product') {
    return 'Looking up a product…'
  }
  if (status.tool === 'compare_products') {
    return 'Comparing products…'
  }
  return 'Working…'
}

export function statusText(status: ToolStatus): string {
  const phrase = toolPhrase(status)
  return status.result_count == null ? phrase : `${phrase} ${String(status.result_count)} found`
}

export function splitAnswer(text: string): AnswerPart[] {
  const parts: AnswerPart[] = []
  let cursor = 0
  for (const match of text.matchAll(PRODUCT_REF)) {
    if (match.index > cursor) {
      parts.push({ kind: 'text', text: text.slice(cursor, match.index) })
    }
    parts.push({ kind: 'product', id: match[1] ?? '' })
    cursor = match.index + match[0].length
  }
  if (cursor < text.length) {
    parts.push({ kind: 'text', text: text.slice(cursor) })
  }
  return parts
}

export function chatErrorText(code: string, message: string): string {
  return quotaText(code) ?? FRIENDLY_ERRORS[code] ?? message
}
