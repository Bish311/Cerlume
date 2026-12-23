import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { ProductPhoto } from './product-photo'

afterEach(cleanup)

function renderPhoto(): HTMLImageElement {
  render(<ProductPhoto src="http://localhost:8000/images/rug.webp" alt="Bish1 rug" />)
  return screen.getByRole('img', { name: 'Bish1 rug' })
}

describe('ProductPhoto', () => {
  it('fills the tile and rounds nothing until the photo has loaded', () => {
    const photo = renderPhoto()
    expect(photo.classList).toContain('data-[shape]:rounded-control')
    expect(photo.classList).toContain('size-full')
    expect(photo.dataset.shape).toBeUndefined()
  })

  it.each([
    ['wide', 800, 159, 'wide'],
    ['square', 800, 800, 'wide'],
    ['tall', 182, 800, 'tall'],
  ])('fits the box of a %s photo to the photo once it loads', (_name, width, height, shape) => {
    const photo = renderPhoto()
    Object.defineProperty(photo, 'naturalWidth', { value: width })
    Object.defineProperty(photo, 'naturalHeight', { value: height })
    fireEvent.load(photo)
    expect(photo.dataset.shape).toBe(shape)
  })
})
