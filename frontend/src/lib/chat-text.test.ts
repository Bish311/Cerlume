import { describe, expect, it } from 'vitest'
import { chatErrorText, splitAnswer, statusText } from './chat-text'

const ID = '6f1d3c1e-0000-4000-8000-000000000001'
const OTHER = '6f1d3c1e-0000-4000-8000-000000000002'

describe('statusText', () => {
  it('describes a finished search with a price cap', () => {
    const status = { tool: 'search_products', query: 'lamps', price_max_cents: 5000, result_count: 8 }
    expect(statusText(status)).toBe('Searching lamps under $50.00… 8 found')
  })

  it('omits the cap and the count when they are missing', () => {
    expect(statusText({ tool: 'search_products', query: 'lamps' })).toBe('Searching lamps…')
  })

  it('names the other tools', () => {
    expect(statusText({ tool: 'get_product', result_count: 1 })).toBe('Looking up a product… 1 found')
    expect(statusText({ tool: 'compare_products', result_count: 3 })).toBe('Comparing products… 3 found')
    expect(statusText({ tool: 'mystery' })).toBe('Working…')
  })
})

describe('splitAnswer', () => {
  it('splits text around a product reference', () => {
    expect(splitAnswer(`Try [[product:${ID}]] now`)).toEqual([
      { kind: 'text', text: 'Try ' },
      { kind: 'product', id: ID },
      { kind: 'text', text: ' now' },
    ])
  })

  it('handles adjacent references and a reference at the edges', () => {
    expect(splitAnswer(`[[product:${ID}]][[product:${OTHER}]]`)).toEqual([
      { kind: 'product', id: ID },
      { kind: 'product', id: OTHER },
    ])
  })

  it('keeps plain text, markup and malformed references as text', () => {
    expect(splitAnswer('<b>hi</b> [[product:nope]]')).toEqual([
      { kind: 'text', text: '<b>hi</b> [[product:nope]]' },
    ])
    expect(splitAnswer('')).toEqual([])
  })
})

describe('chatErrorText', () => {
  it('turns a rate limit into a friendly message', () => {
    expect(chatErrorText('rate_limited', 'x')).toMatch(/too many messages/i)
  })

  it('turns a spent budget into a friendly message', () => {
    expect(chatErrorText('budget_exceeded', 'x')).toMatch(/paused/i)
  })

  it('turns the daily quota codes into friendly messages', () => {
    expect(chatErrorText('waitlisted_quota', 'x')).toBe(
      "You're on the waitlist. Free limits reset at midnight UTC.",
    )
    expect(chatErrorText('daily_quota', 'x')).toBe("You've reached today's limit. It resets at midnight UTC.")
  })

  it('passes other messages through', () => {
    expect(chatErrorText('internal_error', 'internal error')).toBe('internal error')
  })
})
