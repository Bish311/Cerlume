import { cleanup, fireEvent, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import {
  FOUND,
  TITLE,
  deferred,
  inTurn,
  reply,
  searchCount,
  searched,
  sentForm,
  start,
  submit,
} from '../test/search-app'

vi.mock('../lib/supabase', async () => {
  const { liveSupabase } = await import('../test/fake-supabase')
  return { getSupabase: () => liveSupabase.current, sendCode: vi.fn(), verifyCode: vi.fn() }
})

beforeEach(() => {
  sessionStorage.clear()
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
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

function choose(name: string, value: string) {
  fireEvent.change(screen.getByRole('combobox', { name }), { target: { value } })
}

function open() {
  fireEvent.click(filtersButton())
}

function item(name: string) {
  return screen.queryByRole('button', { name: `Remove filter ${name}` })
}

async function results(...later: (() => Promise<Response>)[]) {
  start(null, inTurn(reply(FOUND), ...later))
  submit('grey sofa')
  await screen.findByText(TITLE)
}

describe('search results', () => {
  it('has one hidden heading and no count of what was only understood', async () => {
    await searched(null)
    const headings = screen.getAllByRole('heading', { level: 1 })
    expect(headings.map((heading) => [heading.textContent, heading.className])).toEqual([['Search results', 'sr-only']])
    expect(item('grey')).toBeTruthy()
    expect(filtersButton().textContent).toBe('Filters')
    expect(screen.queryByRole('button', { name: 'Back to all products' })).toBeNull()
  })

  it('sends one search for one select change and none for opening or closing', async () => {
    await searched(null)
    open()
    open()
    open()
    expect(searchCount()).toBe(1)
    choose('material', 'wood')
    expect(filtersButton().textContent).toBe('Filters (1)')
    await waitFor(() => {
      expect(searchCount()).toBe(2)
    })
    expect(sentForm().get('filters')).toBe('{"material":"wood"}')
    await screen.findByText(TITLE)
    expect(searchCount()).toBe(2)
  })

  it('sends one search for a removed item and keeps focus on the filter row', async () => {
    const late = deferred()
    await results(late.answer)
    fireEvent.click(screen.getByRole('button', { name: 'Remove filter grey' }))
    expect(item('grey')).toBeNull()
    await waitFor(() => {
      expect(searchCount()).toBe(2)
    })
    const row = screen.getByRole('group', { name: 'Search filters' })
    expect(document.activeElement).toBe(row)
    expect(sentForm().get('cleared')).toBe('["colour"]')
    await late.arrive(Response.json({ ...FOUND, parsed: {} }))
    expect(document.activeElement).toBe(row)
    expect(searchCount()).toBe(2)
  })

  it('sends one search when a double-click lands on the item that slid into place', async () => {
    start(null, reply({ ...FOUND, parsed: { colour: 'grey', material: 'wood' } }))
    submit('grey sofa')
    await screen.findByText(TITLE)
    fireEvent.click(screen.getByRole('button', { name: 'Remove filter grey' }), { detail: 1 })
    fireEvent.click(screen.getByRole('button', { name: 'Remove filter wood' }), { detail: 2 })
    expect(item('wood')).toBeTruthy()
    await screen.findByText(TITLE)
    expect(searchCount()).toBe(2)
    expect(sentForm().get('cleared')).toBe('["colour"]')
  })

  it('keeps the readout and Filters while a search runs and after it fails', async () => {
    const late = deferred()
    await results(late.answer)
    open()
    choose('material', 'wood')
    await waitFor(() => {
      expect(searchCount()).toBe(2)
    })
    expect(item('grey')).toBeTruthy()
    expect(item('wood')).toBeTruthy()
    expect(select('material')?.value).toBe('wood')
    await late.arrive(Response.json({ error: 'search_failed', message: 'Search is down', trace_id: 't1' }, { status: 500 }))
    expect(screen.getByRole('alert').textContent).toContain('Search is down')
    expect(item('grey')).toBeTruthy()
    expect(item('wood')).toBeTruthy()
    expect(filtersButton().textContent).toBe('Filters (1)')
  })

  it('keeps the readout and Filters when nothing matched', async () => {
    start(null, reply({ ...FOUND, hits: [], relaxed: ['colour'] }))
    submit('grey sofa')
    await screen.findByText('No products matched your search', { ignore: '[role=status]' })
    expect(item('grey (optional)')).toBeTruthy()
    expect(filtersButton()).toBeTruthy()
  })

  it('drops the old readout when a new search is typed', async () => {
    const late = deferred()
    await results(late.answer)
    submit('blue lamp')
    await screen.findByRole('status')
    expect(item('grey')).toBeNull()
    expect(filtersButton()).toBeTruthy()
    await late.arrive(Response.json({ ...FOUND, parsed: { colour: 'blue' } }))
    expect(item('blue')).toBeTruthy()
  })
})
