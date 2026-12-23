import { describe, expect, it } from 'vitest'
import { IMAGE_ACCEPT, imageProblem } from './image-limit'

const WRONG = 'Choose a JPEG, PNG or WebP photo.'

describe('image types', () => {
  it.each(['image/jpeg', 'image/png', 'image/webp'])('accepts %s', (type) => {
    expect(imageProblem(new File(['x'], 'bish1', { type }))).toBeNull()
  })

  it.each(['image/gif', 'image/svg+xml', 'image/heic', 'text/plain', ''])('rejects the type "%s"', (type) => {
    expect(imageProblem(new File(['x'], 'bish1', { type }))).toBe(WRONG)
  })

  it('offers the same three types in the file picker', () => {
    expect(IMAGE_ACCEPT).toBe('image/jpeg,image/png,image/webp')
  })
})
