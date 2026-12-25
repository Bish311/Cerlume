import { cleanup, fireEvent, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { choose, filtersButton, item, opened, found, select, sent } from '../test/filter-menus'
import { FOUND, KEY, TITLE, searchCount, start } from '../test/search-app'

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

async function reloaded() {
  cleanup()
  start(null)
  await screen.findByText(TITLE)
  fireEvent.click(filtersButton())
}

describe('the filter menus after a reload', () => {
  it.each([
    ['another value', 'material', 'wood'],
    ['Any', 'colour', ''],
  ])('show the results on screen when it came during the wait: %s', async (_name, field, value) => {
    await opened(found({ colour: 'grey' }))
    choose(field, value)
    await reloaded()
    await new Promise((resolve) => setTimeout(resolve, 600))
    expect(searchCount()).toBe(0)
    expect(select('colour').value).toBe('grey')
    expect(select('material').value).toBe('')
    expect(item('grey')).toBeTruthy()
    expect(filtersButton().textContent).toBe('Filters (1)')
  })

  it('forget an unsent Any for the next change', async () => {
    await opened(found({ colour: 'grey' }))
    choose('colour', '')
    await reloaded()
    choose('material', 'wood')
    expect(await sent(1)).toEqual([{ material: 'wood' }, []])
  })

  it('show a choice and an Any that wait for a lost photo', async () => {
    const query = { text: '', filters: {}, cleared: [] }
    const submitted = { ...query, hadImage: true }
    sessionStorage.setItem(KEY, JSON.stringify({ v: 3, query, submitted, response: FOUND }))
    await reloaded()
    choose('material', 'wood')
    choose('colour', '')
    expect(select('material').value).toBe('wood')
    expect(select('colour').value).toBe('')
    expect(filtersButton().textContent).toBe('Filters (1)')
    expect(item('grey')).toBeTruthy()
    expect(item('wood')).toBeNull()
    expect(searchCount()).toBe(0)
  })
})
