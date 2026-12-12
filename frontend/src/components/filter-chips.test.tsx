import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { FilterChips } from './filter-chips'

afterEach(cleanup)

describe('FilterChips', () => {
  it('groups the chips and names relaxed ones in their label', () => {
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
    expect(screen.getByRole('button', { name: 'Remove filter black (relaxed)' })).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Remove filter sofa' })).toBeTruthy()
  })
})
