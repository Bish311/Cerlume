import { describe, expect, it } from 'vitest'
import { makeProduct } from '../test/product-fixture'
import { canModify } from './ownership'

const ROW = makeProduct({ created_by: 'demo-id' })
const OTHER_ROW = makeProduct({ created_by: 'someone-else' })
const DEMO = { id: 'demo-id', app_metadata: { role: 'demo' } }
const ADMIN = { id: 'admin-id', app_metadata: { role: 'admin' } }

describe('canModify', () => {
  it('lets a demo user change only their own rows', () => {
    expect(canModify(DEMO, ROW)).toBe(true)
    expect(canModify(DEMO, OTHER_ROW)).toBe(false)
  })

  it('lets an admin change every row', () => {
    expect(canModify(ADMIN, OTHER_ROW)).toBe(true)
  })

  it('refuses a user with no role', () => {
    expect(canModify({ id: 'demo-id', app_metadata: {} }, ROW)).toBe(false)
  })
})
