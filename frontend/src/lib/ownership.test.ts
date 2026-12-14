import { describe, expect, it } from 'vitest'
import { makeProduct } from '../test/product-fixture'
import { canModify } from './ownership'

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
