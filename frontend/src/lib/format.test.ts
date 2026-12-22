import { describe, expect, it } from 'vitest'
import {
  formatDate,
  formatMicroUsd,
  formatMillis,
  formatPercent,
  formatPrice,
  formatPriceInput,
  parsePriceCents,
  shortTitle,
} from './format'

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

describe('analytics formatters', () => {
  it('formats a ratio as a percentage', () => {
    expect(formatPercent(0.25)).toBe('25%')
  })

  it('formats milliseconds', () => {
    expect(formatMillis(38)).toBe('38 ms')
  })

  it('formats micro dollars with four decimals', () => {
    expect(formatMicroUsd(150)).toBe('$0.0002')
    expect(formatMicroUsd(2_500_000)).toBe('$2.5000')
  })
})

describe('parsePriceCents', () => {
  it.each([
    ['1299', 129900],
    ['19.99', 1999],
    ['1299.5', 129950],
    ['0.07', 7],
    [' 12.10 ', 1210],
  ])('reads %s as %i cents', (text, cents) => {
    expect(parsePriceCents(text)).toBe(cents)
  })

  it.each(['', 'abc', '-3', '1.234', '1,299'])('rejects %s', (text) => {
    expect(parsePriceCents(text)).toBeNull()
  })
})

describe('formatPriceInput', () => {
  it('writes cents as an editable decimal', () => {
    expect(formatPriceInput(129900)).toBe('1299.00')
  })
})

describe('shortTitle', () => {
  it.each([
    ['BishCo Blocks, 4-Pack', 'BishCo', 'Blocks, 4-Pack'],
    ['BishCo - Oak Desk', 'bishco', 'Oak Desk'],
    ['BishCo: Oak Desk', 'BishCo', 'Oak Desk'],
    ['BishCo – Oak Desk', 'BishCo', 'Oak Desk'],
    ['House Brand - BishCo Oak Desk', 'BishCo', 'Oak Desk'],
    ['House Brand – BishCo Oak Desk', 'BishCo', 'Oak Desk'],
    ['BishCo (Home) Oak Desk', 'BishCo (Home)', 'Oak Desk'],
    ['B+C. Oak Desk', 'B+C.', 'Oak Desk'],
    ['BishCo. Lamp', 'BishCo', 'Lamp'],
    ['BishCo® Lamp', 'BishCo', 'Lamp'],
    ['BishCo™ Lamp', 'BishCo', 'Lamp'],
    ['BishCo | Lamp', 'BishCo', 'Lamp'],
    ['BishCo / Lamp', 'BishCo', 'Lamp'],
    ['BishCo — Lamp', 'BishCo', 'Lamp'],
    ['BishCo .5 L Bottle', 'BishCo', '.5 L Bottle'],
  ])('shortens %s for brand %s', (title, brand, short) => {
    expect(shortTitle(title, brand)).toBe(short)
  })

  it.each([
    ['BishCo Oak Desk', null],
    ['BishCo Oak Desk', ''],
    ['BishCo Oak Desk', 'Bishwayan2 Works'],
    ['BishCo', 'BishCo'],
    ['BishCo - ', 'BishCo'],
    ['BishCores Lamp', 'BishCo'],
    ['MyBishCo Lamp', 'BishCo'],
    ["BishCo's Oak Desk", 'BishCo'],
    ['Set of 2 BishCo Lamps', 'BishCo'],
    ['BxC Oak Desk', 'B.C'],
    ['BishCo-Lite Lamp', 'BishCo'],
    ['BishCo.com Lamp', 'BishCo'],
    ['BishCo_X Lamp', 'BishCo'],
    ['BishCo\u0301 Lamp', 'BishCo'],
    ['BishCo-Oak Desk', 'BishCo'],
  ])('keeps %s for brand %s', (title, brand) => {
    expect(shortTitle(title, brand)).toBe(title)
  })
})
