import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { TableScroll } from './table-scroll'

Element.prototype.scrollIntoView = () => undefined

afterEach(cleanup)

describe('TableScroll', () => {
  it('is a named region that takes focus and scrolls sideways', () => {
    render(
      <TableScroll label="Bish1 rows">
        <table />
      </TableScroll>,
    )
    const region = screen.getByRole('region', { name: 'Bish1 rows' })
    expect(region.getAttribute('tabindex')).toBe('0')
    expect(region.classList.contains('overflow-x-auto')).toBe(true)
  })

  it.each([
    ['keyboard', true, 1],
    ['mouse', false, 0],
  ])('scrolls a control into view for %s focus: %s', (_, visible, calls) => {
    const scroll = vi.spyOn(Element.prototype, 'scrollIntoView')
    scroll.mockClear()
    render(
      <TableScroll label="Bish1 rows">
        <button type="button">Approve</button>
      </TableScroll>,
    )
    const button = screen.getByRole('button')
    vi.spyOn(button, 'matches').mockReturnValue(visible)
    screen.getByRole('region').focus()
    button.focus()
    expect(scroll).toHaveBeenCalledTimes(calls)
  })
})
