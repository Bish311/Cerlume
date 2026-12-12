import { describe, expect, it } from 'vitest'
import { buildSearchForm } from './search'

describe('buildSearchForm', () => {
  it('encodes filters and cleared fields as json form fields', () => {
    const form = buildSearchForm({
      text: 'low sofa',
      filters: { colour: 'grey', price_max_cents: 90000 },
      cleared: ['style'],
      sessionId: 'session-bish1',
    })
    expect(form.get('text')).toBe('low sofa')
    expect(form.get('filters')).toBe('{"colour":"grey","price_max_cents":90000}')
    expect(form.get('cleared')).toBe('["style"]')
    expect(form.get('session_id')).toBe('session-bish1')
    expect(form.has('image')).toBe(false)
  })

  it('attaches the image and omits empty text', () => {
    const image = new File(['bytes'], 'chair.png', { type: 'image/png' })
    const form = buildSearchForm({ text: '', image, filters: {} })
    expect(form.has('text')).toBe(false)
    expect(form.get('image')).toBeInstanceOf(File)
    expect(form.get('cleared')).toBe('[]')
  })
})
