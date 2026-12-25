import { cleanup, fireEvent, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { FOUND, deferred, reply, start, submit } from '../test/search-app'

vi.mock('../lib/supabase', async () => {
  const { liveSupabase } = await import('../test/fake-supabase')
  return { getSupabase: () => liveSupabase.current, sendCode: vi.fn(), verifyCode: vi.fn() }
})

const EMPTY = 'No products matched your search'
const WITH_FILTERS = 'Try fewer words, or remove one of the filters above.'
const NOTHING = { ...FOUND, hits: [], parsed: {} }

beforeEach(() => {
  sessionStorage.clear()
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
})

afterEach(() => {
  cleanup()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

async function hintAfter(text: string): Promise<string | undefined> {
  submit(text)
  return (await screen.findByText(EMPTY, { ignore: '[role=status]' })).nextElementSibling?.textContent ?? undefined
}

function addPhoto() {
  const file = new File(['bish1'], 'bish1.png', { type: 'image/png' })
  fireEvent.change(screen.getByLabelText('Search with a photo'), { target: { files: [file] } })
}

describe('search loading and empty results', () => {
  it('shows placeholder tiles while the search runs', async () => {
    const late = deferred()
    start(null, late.answer)
    submit('grey sofa')
    expect((await screen.findByRole('status')).textContent).toBe('Loading products')
    expect(screen.getAllByRole('status')).toHaveLength(1)
  })

  it('mentions the filters above when the search understood one', async () => {
    start(null, reply({ ...FOUND, hits: [] }))
    expect(await hintAfter('grey sofa')).toBe(`${WITH_FILTERS} See all products`)
  })

  it('mentions only the words when nothing can be removed', async () => {
    start(null, reply(NOTHING))
    expect(await hintAfter('grey sofa')).toBe('Try fewer words. See all products')
    fireEvent.change(screen.getByLabelText('Search products'), { target: { value: '' } })
    expect(screen.getByText('Try fewer words.', { exact: false })).toBeTruthy()
  })

  it('mentions the filters above when one is set by hand', async () => {
    start(null, reply(NOTHING))
    await hintAfter('grey sofa')
    fireEvent.click(screen.getByRole('button', { name: /^Filters/ }))
    fireEvent.change(screen.getByRole('combobox', { name: 'material' }), { target: { value: 'wood' } })
    expect(await screen.findByText(WITH_FILTERS, { exact: false })).toBeTruthy()
  })

  it('offers only the way to all products for a photo search with no words and no filter', async () => {
    start(null, reply(NOTHING))
    addPhoto()
    expect(await hintAfter('')).toBe('See all products')
  })

  it('links to all products after the hint sentence', async () => {
    start(null, reply(NOTHING))
    submit('grey sofa')
    const message = await screen.findByText(EMPTY, { ignore: '[role=status]' })
    const hint = message.nextElementSibling as HTMLElement
    expect(within(hint).getByRole('link', { name: 'See all products' }).getAttribute('href')).toBe('/all')
  })
})
