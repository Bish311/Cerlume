import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { FilterChips } from './filter-chips'

afterEach(cleanup)

describe('FilterChips', () => {
  it('groups the chips and marks relaxed ones as optional on the chip and in its name', () => {
    render(
      <FilterChips
        chips={[
          { field: 'colour', label: 'black', relaxed: true },
          { field: 'category', label: 'sofa', relaxed: false },
        ]}
        onRemove={() => undefined}
      />,
    )
    expect(screen.getByRole('group', { name: 'Applied filters' })).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Remove filter black (optional)' }).textContent).toBe('black (optional)')
    expect(screen.getByRole('button', { name: 'Remove filter sofa' })).toBeTruthy()
  })

  it('reads Showing, then one item per understood filter', () => {
    render(
      <FilterChips
        chips={[
          { field: 'colour', label: 'brown', relaxed: false },
          { field: 'material', label: 'wood', relaxed: false },
        ]}
        onRemove={() => undefined}
      />,
    )
    const group = screen.getByRole('group', { name: 'Applied filters' })
    expect([...group.children].map((child) => child.textContent)).toEqual(['Showing', 'brown', 'wood'])
  })

  it('gives only a named colour a swatch that screen readers skip', () => {
    render(
      <FilterChips
        chips={[
          { field: 'colour', label: 'brown', relaxed: false },
          { field: 'material', label: 'wood', relaxed: false },
        ]}
        onRemove={() => undefined}
      />,
    )
    const colour = screen.getByRole('button', { name: 'Remove filter brown' })
    expect(colour.querySelector('[data-colour]')?.getAttribute('data-colour')).toBe('brown')
    expect(colour.querySelector('[data-colour]')?.getAttribute('aria-hidden')).toBe('true')
    expect(screen.getByRole('button', { name: 'Remove filter wood' }).querySelector('[data-colour]')).toBeNull()
  })

  it('draws no swatch for the colour other', () => {
    render(<FilterChips chips={[{ field: 'colour', label: 'other', relaxed: false }]} onRemove={() => undefined} />)
    expect(screen.getByRole('button', { name: 'Remove filter other' }).querySelector('[data-colour]')).toBeNull()
  })

  it.each([
    ['keyboard', 0, 1],
    ['single click', 1, 1],
    ['second click of a double-click', 2, 0],
    ['third click of a triple-click', 3, 0],
  ])('removes on %s (detail %i) this many times: %i', (_, detail, calls) => {
    const onRemove = vi.fn()
    render(<FilterChips chips={[{ field: 'colour', label: 'brown', relaxed: false }]} onRemove={onRemove} />)
    fireEvent.click(screen.getByRole('button', { name: 'Remove filter brown' }), { detail })
    expect(onRemove).toHaveBeenCalledTimes(calls)
  })

  it('renders nothing when there is nothing to show', () => {
    render(<FilterChips chips={[]} onRemove={() => undefined} />)
    expect(screen.queryByText('Showing')).toBeNull()
    expect(screen.queryByRole('group')).toBeNull()
  })
})
