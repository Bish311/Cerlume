import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { stubObjectUrls } from '../test/object-urls'
import { SearchBar } from './search-bar'

beforeEach(() => {
  stubObjectUrls()
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

function show(pending: boolean, image?: File) {
  const onImage = vi.fn()
  const onSubmit = vi.fn()
  render(
    <SearchBar
      text="grey sofa"
      pending={pending}
      image={image}
      onTextChange={() => undefined}
      onSubmit={onSubmit}
      onImage={onImage}
    />,
  )
  return { onImage, onSubmit, form: screen.getByRole('search') }
}

describe('SearchBar', () => {
  it('disables the button while a search is pending', () => {
    show(true)
    expect(screen.getByRole('button', { name: 'Search' }).hasAttribute('disabled')).toBe(true)
  })

  it('enables the button otherwise', () => {
    show(false)
    expect(screen.getByRole('button', { name: 'Search' }).hasAttribute('disabled')).toBe(false)
  })

  it('shows the example search as its placeholder', () => {
    show(false)
    expect(screen.getByLabelText('Search products').getAttribute('placeholder')).toBe('Try "wooden lamp under $80"')
  })

  it('ignores a drop that carries no file', () => {
    const bar = show(false, new File(['b'], 'kept.png'))
    expect(fireEvent.drop(bar.form, { dataTransfer: { files: [] } })).toBe(true)
    expect(bar.onImage).not.toHaveBeenCalled()
  })

  it('passes a file dropped anywhere on the form without searching', () => {
    const bar = show(false)
    const file = new File(['bytes'], 'sofa.png', { type: 'image/png' })
    fireEvent.drop(screen.getByLabelText('Search products'), { dataTransfer: { files: [file] } })
    expect(bar.onImage).toHaveBeenCalledWith(file)
    expect(bar.onSubmit).not.toHaveBeenCalled()
  })

  it('marks the border while a file is dragged over', () => {
    const bar = show(false)
    fireEvent.dragOver(bar.form, { dataTransfer: { types: ['Files'] } })
    expect(bar.form.className).toContain('border-accent')
    fireEvent.dragLeave(bar.form)
    expect(bar.form.className).toContain('border-line')
  })

  it('leaves dragged text to the input', () => {
    const bar = show(false)
    expect(fireEvent.dragOver(bar.form, { dataTransfer: { types: ['text/plain'] } })).toBe(true)
    expect(bar.form.className).toContain('border-line')
  })
})
