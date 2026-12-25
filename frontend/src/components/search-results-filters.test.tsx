import { cleanup, fireEvent, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { FOUND, TITLE, deferred, inTurn, reply, searchBox, searchCount, sentForm, start, submit } from '../test/search-app'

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

function select(name: string): HTMLSelectElement {
  return screen.getByRole<HTMLSelectElement>('combobox', { name })
}

function choose(name: string, value: string) {
  fireEvent.change(select(name), { target: { value } })
}

function item(name: string) {
  return screen.queryByRole('button', { name: `Remove filter ${name}` })
}

function found(parsed: object, relaxed: string[] = []) {
  return reply({ ...FOUND, parsed, relaxed })
}

async function opened(...answers: (() => Promise<Response>)[]) {
  start(null, inTurn(...answers))
  submit('grey sofa')
  await screen.findByText(TITLE)
  fireEvent.click(filtersButton())
}

async function sent(count: number): Promise<[unknown, unknown]> {
  await waitFor(() => {
    expect(searchCount()).toBe(count)
  })
  await screen.findByText(TITLE)
  const form = sentForm()
  return [JSON.parse(form.get('filters') as string), JSON.parse(form.get('cleared') as string)]
}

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

  it.each([
    ['another value', 'material', 'wood'],
    ['Any', 'colour', ''],
  ])('show the results on screen after a reload during the wait: %s', async (_name, field, value) => {
    await opened(found({ colour: 'grey' }))
    choose(field, value)
    cleanup()
    start(null)
    await screen.findByText(TITLE)
    fireEvent.click(filtersButton())
    await new Promise((resolve) => setTimeout(resolve, 600))
    expect(searchCount()).toBe(0)
    expect(select('colour').value).toBe('grey')
    expect(select('material').value).toBe('')
    expect(item('grey')).toBeTruthy()
    expect(filtersButton().textContent).toBe('Filters (1)')
  })
})
