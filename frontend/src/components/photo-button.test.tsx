import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { stubObjectUrls } from '../test/object-urls'
import { PhotoButton } from './photo-button'

beforeEach(() => {
  stubObjectUrls()
})

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

const FILE = new File(['bytes'], 'chair.png', { type: 'image/png' })

describe('PhotoButton', () => {
  it('keeps the file input labelled and focusable while hidden', () => {
    render(<PhotoButton image={undefined} onImage={() => undefined} />)
    const input = screen.getByLabelText('Search with a photo')
    expect(input.getAttribute('type')).toBe('file')
    expect(input.className).toBe('sr-only')
    expect(input.getAttribute('accept')).toBe('image/jpeg,image/png,image/webp')
    expect(screen.queryByRole('img')).toBeNull()
    expect(screen.queryByRole('button', { name: 'Remove photo' })).toBeNull()
  })

  it('clears the file input after reading so the same file can be chosen again', () => {
    const onImage = vi.fn()
    const valueSetter = vi.spyOn(HTMLInputElement.prototype, 'value', 'set')
    render(<PhotoButton image={undefined} onImage={onImage} />)
    fireEvent.change(screen.getByLabelText('Search with a photo'), { target: { files: [FILE] } })
    expect(onImage).toHaveBeenCalledWith(FILE)
    expect(valueSetter).toHaveBeenCalledWith('')
  })

  it('shows the chosen photo and removes it', () => {
    const onImage = vi.fn()
    render(<PhotoButton image={FILE} onImage={onImage} />)
    expect(screen.getByRole('img', { name: 'Your photo' }).getAttribute('src')).toBe('blob:bish-1')
    fireEvent.click(screen.getByRole('button', { name: 'Remove photo' }))
    expect(onImage).toHaveBeenCalledWith(undefined)
    expect(document.activeElement).toBe(screen.getByLabelText('Search with a photo'))
  })

  it('takes no focus when it appears', () => {
    render(<PhotoButton image={FILE} onImage={() => undefined} />)
    expect(document.activeElement).toBe(document.body)
  })
})
