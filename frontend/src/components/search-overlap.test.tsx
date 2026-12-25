import { act, cleanup, fireEvent, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { FOUND, TITLE, inTurn, reply, searchCount, start, submit } from '../test/search-app'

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
  vi.useRealTimers()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

async function pass(ms: number) {
  await act(() => vi.advanceTimersByTimeAsync(ms))
}

function held() {
  let release: (response: Response) => void = () => undefined
  const promise = new Promise<Response>((done) => (release = done))
  return {
    answer: () => promise,
    async arrive(body: unknown, status = 200) {
      release(Response.json(body, { status }))
      await pass(10)
    },
  }
}

function choose(name: string, value: string) {
  fireEvent.change(screen.getByRole('combobox', { name }), { target: { value } })
}

function line(): string[] {
  const names: string[] = []
  for (const button of screen.queryAllByRole('button', { name: /^Remove filter/ })) {
    names.push(button.textContent)
  }
  return names
}

describe('a choice made while an earlier search is still out', () => {
  it.each([
    ['succeeds', { ...FOUND, parsed: { colour: 'black', material: 'wood' } }, 200],
    ['fails', { error: 'search_failed', message: 'Search is down', trace_id: 't1' }, 500],
  ])('stays in Showing when the second search %s', async (_, body, status) => {
    const first = held()
    const second = held()
    start(null, inTurn(reply(FOUND), first.answer, second.answer))
    submit('grey sofa')
    await screen.findByText(TITLE)
    vi.useFakeTimers()
    fireEvent.click(screen.getByRole('button', { name: /^Filters/ }))
    choose('material', 'wood')
    await pass(500)
    choose('colour', 'black')
    await pass(300)
    await first.arrive({ ...FOUND, parsed: { colour: 'grey', material: 'wood' } })
    expect(line()).toEqual(['black', 'wood'])
    await pass(200)
    expect(searchCount()).toBe(3)
    expect(line()).toEqual(['black', 'wood'])
    await second.arrive(body, status)
    expect(line()).toEqual(['black', 'wood'])
  })
})
