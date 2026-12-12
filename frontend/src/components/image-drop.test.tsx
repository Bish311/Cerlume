import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ImageDrop } from './image-drop'

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

describe('ImageDrop', () => {
  it('clears the file input after reading so the same file can be chosen again', () => {
    const onImage = vi.fn()
    const valueSetter = vi.spyOn(HTMLInputElement.prototype, 'value', 'set')
    render(<ImageDrop image={undefined} onImage={onImage} />)
    const file = new File(['bytes'], 'chair.png', { type: 'image/png' })
    fireEvent.change(screen.getByLabelText(/search by image/i), { target: { files: [file] } })
    expect(onImage).toHaveBeenCalledWith(file)
    expect(valueSetter).toHaveBeenCalledWith('')
  })

  it('ignores a drop that carries no file', () => {
    const onImage = vi.fn()
    render(<ImageDrop image={new File(['b'], 'kept.png')} onImage={onImage} />)
    const zone = screen.getByLabelText(/search by image/i).closest('div')
    if (!zone) {
      throw new Error('drop zone missing')
    }
    fireEvent.drop(zone, { dataTransfer: { files: [] } })
    expect(onImage).not.toHaveBeenCalled()
  })

  it('passes a dropped file on', () => {
    const onImage = vi.fn()
    render(<ImageDrop image={undefined} onImage={onImage} />)
    const file = new File(['bytes'], 'sofa.png', { type: 'image/png' })
    const zone = screen.getByLabelText(/search by image/i).closest('div')
    if (!zone) {
      throw new Error('drop zone missing')
    }
    fireEvent.drop(zone, { dataTransfer: { files: [file] } })
    expect(onImage).toHaveBeenCalledWith(file)
  })
})
