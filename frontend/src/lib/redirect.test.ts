import { describe, expect, it } from 'vitest'
import { loginPath, safeNext } from './redirect'

describe('safeNext', () => {
  it('keeps a local path with its query', () => {
    expect(safeNext('/dashboard/edit/7?tab=1')).toBe('/dashboard/edit/7?tab=1')
  })

  it.each([null, '', 'https://example.com/x', '//example.com', 'dashboard', '/\\example.com', '/\t/evil.com', '/\n/evil.com', '/\u0000x', '/a b', '/\u00a0/evil.com'])(
    'falls back to the dashboard for %s',
    (value) => {
      expect(safeNext(value)).toBe('/dashboard')
    },
  )
})

describe('loginPath', () => {
  it('encodes the page the visitor wanted', () => {
    expect(loginPath('/dashboard/upload', '?a=1')).toBe('/login?next=%2Fdashboard%2Fupload%3Fa%3D1')
  })
})
