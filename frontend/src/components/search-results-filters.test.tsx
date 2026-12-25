import { cleanup, fireEvent, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { choose, filtersButton, found, item, opened, select, sent } from '../test/filter-menus'
import { FOUND, deferred, searchBox, submit } from '../test/search-app'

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

describe('the filter menus', () => {
  it('show what was understood, optional or not, and count it without the price', async () => {
    await opened(found({ colour: 'grey', material: 'wood', price_max_cents: 8000 }, ['material']))
    expect(select('colour').value).toBe('grey')
    expect(select('material').value).toBe('wood')
    expect(select('style').value).toBe('')
    expect(item('wood (optional)')).toBeTruthy()
    expect(filtersButton().textContent).toBe('Filters (2)')
  })

  it('remove an understood value with Any, then take another one', async () => {
    await opened(found({ colour: 'grey' }), found({}), found({ colour: 'black' }))
    choose('colour', '')
    expect(select('colour').value).toBe('')
    expect(item('grey')).toBeNull()
    expect(filtersButton().textContent).toBe('Filters')
    expect(await sent(2)).toEqual([{ colour: null }, ['colour']])
    choose('colour', 'black')
    expect(select('colour').value).toBe('black')
    expect(await sent(3)).toEqual([{ colour: 'black' }, ['colour']])
    expect(item('black')).toBeTruthy()
  })

  it("remove the shopper's own choice with Any", async () => {
    await opened(found({}), found({ material: 'wood' }), found({}))
    choose('material', 'wood')
    expect(await sent(2)).toEqual([{ material: 'wood' }, []])
    choose('material', '')
    expect(item('wood')).toBeNull()
    expect(await sent(3)).toEqual([{ material: null }, ['material']])
  })

  it.each([
    ['the text untouched', 'grey sofa'],
    ['new text typed and not sent', 'blue lamp'],
  ])('keep an understood value removed when another menu changes during the wait, %s', async (_name, text) => {
    await opened(found({ colour: 'grey' }), found({ material: 'wood' }))
    fireEvent.change(searchBox(), { target: { value: text } })
    choose('colour', '')
    choose('material', 'wood')
    expect(await sent(2)).toEqual([{ colour: null, material: 'wood' }, ['colour']])
    expect(select('colour').value).toBe('')
    expect(select('material').value).toBe('wood')
  })

  it('drop the old understood values while new text is searched', async () => {
    const late = deferred()
    await opened(found({ colour: 'grey' }), late.answer)
    submit('blue lamp')
    await screen.findByRole('status')
    expect(select('colour').value).toBe('')
    expect(filtersButton().textContent).toBe('Filters')
    await late.arrive(Response.json({ ...FOUND, parsed: { colour: 'blue' } }))
    expect(select('colour').value).toBe('blue')
  })
})
