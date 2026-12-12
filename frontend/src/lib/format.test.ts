import { describe, expect, it } from 'vitest'
import { formatDate, formatPrice } from './format'

describe('formatPrice', () => {
  it('formats cents as dollars with grouping', () => {
    expect(formatPrice(129900)).toBe('$1,299.00')
  })

  it('formats zero', () => {
    expect(formatPrice(0)).toBe('$0.00')
  })
})

describe('formatDate', () => {
  it('formats an iso timestamp as a medium utc date', () => {
    expect(formatDate('2026-12-12T23:30:00Z')).toBe('Dec 12, 2026')
  })
})
