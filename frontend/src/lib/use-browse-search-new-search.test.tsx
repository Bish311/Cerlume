import { act, cleanup } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { chooseCategory, pass, renderBrowse, submitSearch, type BrowseHook } from '../test/browse-hook'

const KEY = 'cerlume.browse'
const RESPONSE = { hits: [], parsed: {}, relaxed: [], trace_id: 'trace-bish1' }
const EXPIRED = { error: 'sign_in_required', message: 'Sign in again', trace_id: 'trace-bish1' }

let fetchStub = vi.fn<typeof fetch>()

beforeEach(() => {
  vi.useFakeTimers()
  sessionStorage.clear()
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
  fetchStub = vi.fn<typeof fetch>(() => Promise.resolve(Response.json(RESPONSE)))
  vi.stubGlobal('fetch', fetchStub)
})

afterEach(() => {
  cleanup()
  vi.useRealTimers()
  sessionStorage.clear()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

function sent(): { text: unknown; filters: unknown; cleared: unknown } {
  const body = fetchStub.mock.calls.at(-1)?.[1]?.body as FormData
  const filters: unknown = JSON.parse(body.get('filters') as string)
  const cleared: unknown = JSON.parse(body.get('cleared') as string)
  return { text: body.get('text'), filters, cleared }
}

async function filtered() {
  const hook = renderBrowse()
  await submitSearch(hook, 'grey sofa')
  await chooseCategory(hook)
  expect(sent().filters).toEqual({ category: 'lamp' })
  return hook
}

function expectNoFilters(hook: BrowseHook) {
  expect(hook.result.current.query.filters).toEqual({})
  expect(hook.result.current.query.cleared).toEqual([])
}

function photo(): File {
  return new File(['x'], 'sofa.jpg', { type: 'image/jpeg' })
}

describe('an old filter and a new search', () => {
  it('starts without filters for new text from another page', async () => {
    const hook = await filtered()
    await submitSearch(hook, 'running shoes')
    expect(sent()).toEqual({ text: 'running shoes', filters: {}, cleared: [] })
    expectNoFilters(hook)
    expect(hook.result.current.submitted?.filters).toEqual({})
  })

  it('starts without filters for new text on the results page, after a removed item', async () => {
    const hook = await filtered()
    act(() => {
      hook.result.current.removeChip('colour')
    })
    await pass(10)
    await submitSearch(hook, 'running shoes')
    expect(sent()).toEqual({ text: 'running shoes', filters: {}, cleared: [] })
    expectNoFilters(hook)
  })

  it('starts without filters for a new photo', async () => {
    const hook = await filtered()
    act(() => {
      hook.result.current.removeChip('colour')
    })
    await pass(10)
    act(() => {
      hook.result.current.setImage(photo())
    })
    await submitSearch(hook)
    expect(sent()).toEqual({ text: 'grey sofa', filters: {}, cleared: [] })
    expectNoFilters(hook)
    expect(hook.result.current.submitted?.filters).toEqual({})
  })

  it('keeps the filters when the same text and photo are sent again', async () => {
    const hook = renderBrowse()
    act(() => {
      hook.result.current.setImage(photo())
    })
    await submitSearch(hook, 'grey sofa')
    await chooseCategory(hook)
    await submitSearch(hook, 'grey sofa ')
    expect(fetchStub).toHaveBeenCalledTimes(3)
    expect(sent().filters).toEqual({ category: 'lamp' })
    expect(hook.result.current.submitted?.filters).toEqual({ category: 'lamp' })
  })

  it('leaves no hidden filter after an empty submit', async () => {
    const hook = await filtered()
    await submitSearch(hook, '')
    expect(hook.result.current.search.isIdle).toBe(true)
    expectNoFilters(hook)
    await submitSearch(hook, 'grey sofa')
    expect(sent().filters).toEqual({})
  })

  it('drops a filter chosen less than 500 ms before new text is sent', async () => {
    const hook = renderBrowse()
    await submitSearch(hook, 'grey sofa')
    act(() => {
      hook.result.current.setText('running shoes')
    })
    await chooseCategory(hook, 100)
    await submitSearch(hook)
    await pass(5000)
    expect(fetchStub).toHaveBeenCalledTimes(2)
    expect(sent()).toEqual({ text: 'running shoes', filters: {}, cleared: [] })
    expectNoFilters(hook)
  })

  it('starts without filters when the session expired before the new search', async () => {
    const hook = await filtered()
    fetchStub.mockImplementation(() => Promise.resolve(Response.json(EXPIRED, { status: 401 })))
    await submitSearch(hook, 'grey sofa')
    expect(hook.result.current.signInNeeded).toBe(true)
    await submitSearch(hook, 'running shoes')
    expect(sent()).toEqual({ text: 'running shoes', filters: {}, cleared: [] })
    expectNoFilters(hook)
  })

  it('does not restore filters of a search that has no saved results', () => {
    const query = { text: 'grey sofa', filters: { category: 'lamp' }, cleared: ['colour'] }
    sessionStorage.setItem(KEY, JSON.stringify({ v: 2, query }))
    const hook = renderBrowse()
    expect(hook.result.current.query.text).toBe('grey sofa')
    expectNoFilters(hook)
  })
})
