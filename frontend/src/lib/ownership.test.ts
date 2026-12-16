import { describe, expect, it } from 'vitest'
import { makeProduct } from '../test/product-fixture'
import { canModify, hasOwnPrivateProduct } from './ownership'

const ROW = makeProduct({ is_mine: true })
const OTHER_ROW = makeProduct({ is_mine: false })
const DEMO = { app_metadata: { role: 'demo' } }
const ADMIN = { app_metadata: { role: 'admin' } }

describe('canModify', () => {
  it('lets a demo user change only their own rows', () => {
    expect(canModify(DEMO, ROW)).toBe(true)
    expect(canModify(DEMO, OTHER_ROW)).toBe(false)
  })

  it('lets an admin change every row', () => {
    expect(canModify(ADMIN, OTHER_ROW)).toBe(true)
  })

  it('refuses a user with no role', () => {
    expect(canModify({ app_metadata: {} }, ROW)).toBe(false)
  })
})

describe('hasOwnPrivateProduct', () => {
  const PRIVATE_MINE = makeProduct({ is_mine: true, visibility: 'private' })
  const PUBLIC_MINE = makeProduct({ is_mine: true, visibility: 'public' })
  const PRIVATE_OTHER = makeProduct({ is_mine: false, visibility: 'private' })

  it('is true when one of the products is mine and private', () => {
    expect(hasOwnPrivateProduct([PUBLIC_MINE, PRIVATE_MINE])).toBe(true)
  })

  it('is false for public products, other people products and an empty list', () => {
    expect(hasOwnPrivateProduct([PUBLIC_MINE, PRIVATE_OTHER])).toBe(false)
    expect(hasOwnPrivateProduct([])).toBe(false)
  })
})
