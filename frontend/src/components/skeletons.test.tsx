import { cleanup, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { GridSkeleton, HomeSkeleton } from './skeletons'

afterEach(cleanup)

function pulses(container: HTMLElement): string[] {
  return container.innerHTML.match(/[\w-]*:?animate-pulse/g) ?? []
}

describe('GridSkeleton', () => {
  it('shows one hidden tile per item and one status', () => {
    const { container } = render(<GridSkeleton count={3} />)
    const list = within(container).getByRole('list', { hidden: true })
    expect(list.getAttribute('aria-hidden')).toBe('true')
    expect(within(list).getAllByRole('listitem', { hidden: true })).toHaveLength(3)
    expect(screen.getAllByRole('status')).toHaveLength(1)
    expect(screen.getByRole('status').textContent).toBe('Loading products')
  })
})

describe('HomeSkeleton', () => {
  it('has one status and keeps its placeholders out of reach', () => {
    const { container } = render(<HomeSkeleton />)
    expect(screen.getAllByRole('status')).toHaveLength(1)
    expect(screen.getByRole('status').textContent).toBe('Loading products')
    expect(screen.queryByRole('list')).toBeNull()
    const lists = within(container).getAllByRole('list', { hidden: true })
    expect(lists.every((list) => list.closest('[aria-hidden="true"][inert]'))).toBe(true)
  })
})

describe('placeholder motion', () => {
  it.each([
    ['grid', <GridSkeleton count={2} />],
    ['home', <HomeSkeleton />],
  ])('pulses the %s placeholders only when motion is allowed', (_, skeleton) => {
    const { container } = render(skeleton)
    expect(new Set(pulses(container))).toEqual(new Set(['motion-safe:animate-pulse']))
  })
})
