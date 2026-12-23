import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { VOCAB_FIELDS } from '../lib/vocab'
import { stubApi } from '../test/catalogue-api'
import { renderApp } from '../test/render-app'
import { FilterPanel } from './filter-panel'

vi.mock('../lib/supabase', async () => {
  const { fakeSupabase } = await import('../test/fake-supabase')
  return { getSupabase: () => fakeSupabase(null) }
})

afterEach(() => {
  cleanup()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

function filtersButton(): HTMLElement {
  return screen.getByRole('button', { name: /^Filters/ })
}

function select(name: string): HTMLSelectElement | null {
  return screen.queryByRole<HTMLSelectElement>('combobox', { name })
}

function open() {
  fireEvent.click(filtersButton())
}

describe('FilterPanel', () => {
  it('keeps the five selects out of the page until Filters is pressed', () => {
    render(<FilterPanel filters={{}} onChange={() => undefined} />)
    expect(filtersButton().textContent).toBe('Filters')
    expect(filtersButton().getAttribute('aria-expanded')).toBe('false')
    expect(filtersButton().getAttribute('aria-controls')).toBeNull()
    expect(screen.queryByRole('combobox')).toBeNull()
    open()
    expect(filtersButton().getAttribute('aria-expanded')).toBe('true')
    const panel = document.getElementById(filtersButton().getAttribute('aria-controls') ?? '')
    expect(panel?.querySelectorAll('select')).toHaveLength(VOCAB_FIELDS.length)
    for (const field of VOCAB_FIELDS) {
      expect(select(field)).toBeTruthy()
    }
    open()
    expect(screen.queryByRole('combobox')).toBeNull()
  })

  it('names the options without hyphens and keeps their values', () => {
    render(<FilterPanel filters={{}} onChange={() => undefined} />)
    open()
    const option = screen.getByRole<HTMLOptionElement>('option', { name: 'faux leather' })
    expect(option.value).toBe('faux-leather')
    expect(screen.queryByRole('option', { name: 'tv-stand' })).toBeNull()
  })

  it('counts the values set in the five selects only', () => {
    const filters = { colour: 'brown', material: 'wood', style: null, price_max_cents: 8000 }
    render(<FilterPanel filters={filters} onChange={() => undefined} />)
    expect(filtersButton().textContent).toBe('Filters (2)')
  })

  it('closes on Escape inside the panel and returns focus to the button', () => {
    render(<FilterPanel filters={{}} onChange={() => undefined} />)
    open()
    fireEvent.keyDown(document.body, { key: 'Escape' })
    fireEvent.keyDown(filtersButton(), { key: 'Escape' })
    expect(filtersButton().getAttribute('aria-expanded')).toBe('true')
    select('colour')?.focus()
    fireEvent.keyDown(screen.getByRole('combobox', { name: 'colour' }), { key: 'Escape' })
    expect(filtersButton().getAttribute('aria-expanded')).toBe('false')
    expect(screen.queryByRole('combobox')).toBeNull()
    expect(document.activeElement).toBe(filtersButton())
  })

  it.each(['/', '/d/shoes', '/all'])('has no Filters button on %s', async (path) => {
    sessionStorage.clear()
    vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
    stubApi()
    renderApp(path)
    expect((await screen.findAllByText(/Bish1/)).length).toBeGreaterThan(0)
    expect(screen.queryByRole('button', { name: /^Filters/ })).toBeNull()
  })
})
