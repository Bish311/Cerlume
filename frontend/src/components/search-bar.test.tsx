import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { SearchBar } from './search-bar'

afterEach(cleanup)

function show(pending: boolean) {
  render(<SearchBar text="grey sofa" pending={pending} onTextChange={() => undefined} onSubmit={() => undefined} />)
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
})
