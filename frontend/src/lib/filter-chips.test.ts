import { describe, expect, it } from 'vitest'
import { chipsFromResponse } from './filter-chips'

describe('chipsFromResponse', () => {
  it('labels parsed filters and flags relaxed ones', () => {
    expect(chipsFromResponse({ colour: 'black', price_max_cents: 5000 }, ['colour'])).toEqual([
      { field: 'colour', label: 'black', relaxed: true },
      { field: 'price_max_cents', label: 'under $50.00', relaxed: false },
    ])
  })

  it('skips empty values and labels the remaining kinds', () => {
    expect(
      chipsFromResponse({ category: 'sofa', price_min_cents: 10000, in_stock: true, style: null }, []),
    ).toEqual([
      { field: 'category', label: 'sofa', relaxed: false },
      { field: 'price_min_cents', label: 'over $100.00', relaxed: false },
      { field: 'in_stock', label: 'in stock', relaxed: false },
    ])
  })

  it('shows a space where a value has a hyphen', () => {
    const chips = chipsFromResponse({ category: 'tv-stand', material: 'faux-leather' }, [])
    expect(chips.map((chip) => [chip.field, chip.label])).toEqual([
      ['category', 'tv stand'],
      ['material', 'faux leather'],
    ])
  })

  it('returns nothing when no filter was parsed', () => {
    expect(chipsFromResponse({}, [])).toEqual([])
  })
})
