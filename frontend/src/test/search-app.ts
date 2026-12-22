import { act, fireEvent, screen } from '@testing-library/react'
import { expect, vi } from 'vitest'
import { fakeSupabase, liveSupabase } from './fake-supabase'
import { makeProduct } from './product-fixture'
import { renderApp } from './render-app'

export const KEY = 'cerlume.browse'
export const TITLE = 'Bish1 grey sofa'
export const FOUND = {
  hits: [{ score: 0.9, product: makeProduct({ title: TITLE }) }],
  parsed: { colour: 'grey' },
  relaxed: [],
  trace_id: 'trace-bish1',
}
export const SIGN_IN_REQUIRED = { error: 'sign_in_required', message: 'Sign in to continue', trace_id: 'trace-bish2' }

let fetchStub: ReturnType<typeof vi.fn>
export let router: ReturnType<typeof renderApp>

function found(): Promise<Response> {
  return Promise.resolve(Response.json(FOUND))
}

export function start(session: unknown, answer: () => Promise<Response> = found) {
  const supabase = fakeSupabase(session, () => {
    supabase.emit('SIGNED_OUT', null)
    return Promise.resolve({ error: null })
  })
  liveSupabase.current = supabase
  fetchStub = vi.fn((url: string) =>
    url.endsWith('/api/search') ? answer() : Promise.resolve(Response.json({ departments: [] })),
  )
  vi.stubGlobal('fetch', fetchStub)
  router = renderApp('/')
}

export function sentForm(): FormData {
  const call = vi.mocked(fetch).mock.calls.at(-1)
  return call?.[1]?.body as FormData
}

export function reply(body: unknown, status = 200): () => Promise<Response> {
  return () => Promise.resolve(Response.json(body, { status }))
}

export function inTurn(...answers: (() => Promise<Response>)[]): () => Promise<Response> {
  let next = 0
  return () => {
    const answer = answers[next] ?? reply(FOUND)
    next += 1
    return answer()
  }
}

export function deferred() {
  let resolve: (response: Response) => void = () => undefined
  const promise = new Promise<Response>((done) => {
    resolve = done
  })
  return {
    answer: () => promise,
    async arrive(response: Response) {
      await act(async () => {
        resolve(response)
        await new Promise((settled) => setTimeout(settled, 50))
      })
    },
  }
}

export function searchBox(): HTMLInputElement {
  return screen.getByLabelText('Search products')
}

export function submit(text: string) {
  fireEvent.change(searchBox(), { target: { value: text } })
  fireEvent.click(screen.getByRole('button', { name: 'Search' }))
}

export async function searched(session: unknown) {
  start(session)
  submit('grey sofa')
  await screen.findByText(TITLE)
}

export function searchCount(): number {
  let count = 0
  for (const [url] of fetchStub.mock.calls) {
    if (typeof url === 'string' && url.endsWith('/api/search')) {
      count += 1
    }
  }
  return count
}

export async function go(path: string) {
  await act(() => router.navigate(path))
}

export function follow(name: string) {
  fireEvent.click(screen.getByRole('link', { name }))
}

export function emit(event: string, session: unknown) {
  act(() => {
    liveSupabase.current.emit(event, session)
  })
}

export function expectCleared() {
  expect(searchBox().value).toBe('')
  expect(screen.queryByText(TITLE)).toBeNull()
  expect(screen.queryByRole('group', { name: 'Applied filters' })).toBeNull()
  expect(sessionStorage.getItem(KEY)).toBeNull()
}

export function expectKept() {
  expect(searchBox().value).toBe('grey sofa')
  expect(screen.getByText(TITLE)).toBeTruthy()
  expect(sessionStorage.getItem(KEY)).not.toBeNull()
}
