import { act, cleanup } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { chooseCategory, pass, renderBrowse, submitSearch, type BrowseHook } from '../test/browse-hook'
import { clearSaved } from './browse-storage'

const KEY = 'cerlume.browse'
const RESPONSE = { hits: [], parsed: { colour: 'grey' }, relaxed: [], trace_id: 'trace-bish1' }

let fetchStub = vi.fn<typeof fetch>()

beforeEach(() => {
  vi.useFakeTimers()
  clearSaved()
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
  fetchStub = vi.fn<typeof fetch>(() => Promise.resolve(Response.json(RESPONSE)))
  vi.stubGlobal('fetch', fetchStub)
})

afterEach(() => {
  cleanup()
  vi.useRealTimers()
  clearSaved()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

function sent(): { image: boolean; filters: unknown; cleared: unknown } {
  const body = fetchStub.mock.calls.at(-1)?.[1]?.body as FormData
  const filters: unknown = JSON.parse(body.get('filters') as string)
  const cleared: unknown = JSON.parse(body.get('cleared') as string)
  return { image: body.has('image'), filters, cleared }
}

async function addPhoto(hook: BrowseHook) {
  act(() => {
    hook.result.current.setImage(new File(['x'], 'sofa.jpg', { type: 'image/jpeg' }))
  })
  await submitSearch(hook)
}

async function addLostPhoto(text: string) {
  const query = { text, filters: {}, cleared: [] }
  const submitted = { ...query, hadImage: true }
  sessionStorage.setItem(KEY, JSON.stringify({ v: 3, query, submitted, response: RESPONSE }))
  const hook = renderBrowse()
  await chooseCategory(hook)
  act(() => {
    hook.result.current.removeChip('colour')
  })
  await pass(10)
  expect(hook.result.current.imageError).toBe('Add the image again to apply filters')
  expect(sessionStorage.getItem(KEY)).toContain('"hadImage":true')
  await addPhoto(hook)
  return hook
}

describe.each([
  ['a photo search', ''],
  ['a text and photo search', 'grey sofa'],
])('adding the lost photo of %s again', (_name, text) => {
  it('keeps the filters and the removed items', async () => {
    await addLostPhoto(text)
    expect(sent()).toEqual({ image: true, filters: { category: 'lamp', colour: null }, cleared: ['colour'] })
  })

  it('starts clean for a different photo afterwards', async () => {
    const hook = await addLostPhoto(text)
    await addPhoto(hook)
    expect(sent()).toEqual({ image: true, filters: {}, cleared: [] })
  })
})
