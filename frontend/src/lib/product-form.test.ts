import { describe, expect, it } from 'vitest'
import { makeProduct } from '../test/product-fixture'
import { buildPatch, uploadFormData, validateValues, valuesFromProduct } from './product-form'

const PRODUCT = makeProduct({
  title: 'Bish1 walnut chair',
  brand: 'Bishwayan2 Works',
  price_cents: 129900,
  inventory_count: 3,
  details: null,
  description: 'A low chair.',
})

describe('buildPatch', () => {
  it('sends only the price when only the price changed', () => {
    const values = { ...valuesFromProduct(PRODUCT), price: '99.50' }
    expect(buildPatch(PRODUCT, values)).toEqual({ price_cents: 9950 })
  })

  it('sends changed text and stock, trimmed', () => {
    const values = { ...valuesFromProduct(PRODUCT), title: ' Bish1 oak chair ', inventory: '8' }
    expect(buildPatch(PRODUCT, values)).toEqual({ title: 'Bish1 oak chair', inventory_count: 8 })
  })

  it.each(['', '   '])('sends an empty brand when a set brand is cleared to "%s"', (brand) => {
    expect(buildPatch(PRODUCT, { ...valuesFromProduct(PRODUCT), brand })).toEqual({ brand: '' })
  })

  it('sends no brand when there was none and it stays empty', () => {
    const bare = makeProduct({ brand: null })
    expect(buildPatch(bare, { ...valuesFromProduct(bare), brand: '  ' })).toEqual({})
  })

  it('is empty when nothing changed', () => {
    expect(buildPatch(PRODUCT, valuesFromProduct(PRODUCT))).toEqual({})
  })
})

describe('validateValues', () => {
  const good = valuesFromProduct(PRODUCT)

  it('accepts a complete form', () => {
    expect(validateValues(good)).toBeNull()
  })

  it('names the bad price, stock and title', () => {
    expect(validateValues({ ...good, price: 'abc' })).toMatch(/price/i)
    expect(validateValues({ ...good, inventory: '-1' })).toMatch(/stock/i)
    expect(validateValues({ ...good, title: '  ' })).toMatch(/title/i)
  })

  it('rejects a price or stock above the database limit', () => {
    expect(validateValues({ ...good, price: '21474836.47' })).toBeNull()
    expect(validateValues({ ...good, price: '21474836.48' })).toMatch(/price is too large/i)
    expect(validateValues({ ...good, inventory: '2147483647' })).toBeNull()
    expect(validateValues({ ...good, inventory: '2147483648' })).toMatch(/stock is too large/i)
  })
})

describe('uploadFormData', () => {
  it('builds the multipart fields the upload route expects', () => {
    const image = new File(['x'], 'chair.jpg', { type: 'image/jpeg' })
    const form = uploadFormData({ ...valuesFromProduct(PRODUCT), brand: '' }, image)
    expect(form.get('title')).toBe('Bish1 walnut chair')
    expect(form.get('price_cents')).toBe('129900')
    expect(form.get('inventory_count')).toBe('3')
    expect(form.has('brand')).toBe(false)
    expect(form.get('image')).toBeInstanceOf(File)
  })
})
