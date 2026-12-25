import { act, cleanup, fireEvent, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { DEMO_SESSION } from '../test/fake-supabase'
import { TITLE, emit, expectCleared, go, searchCount, searched, sentForm } from '../test/search-app'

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

describe('leaving the results while a filter change waits', () => {
  it('still sends the one search, and Back shows it', async () => {
    await searched(null)
    vi.useFakeTimers()
    fireEvent.click(screen.getByRole('button', { name: /^Filters/ }))
    fireEvent.change(screen.getByRole('combobox', { name: 'material' }), { target: { value: 'wood' } })
    await go('/chat')
    await pass(500)
    expect(searchCount()).toBe(2)
    expect(sentForm().get('filters')).toBe('{"material":"wood"}')
    await go('/')
    await pass(50)
    expect(screen.getByText(TITLE)).toBeTruthy()
    expect(searchCount()).toBe(2)
  })
})

describe('the user changing while a filter change waits', () => {
  it('drops the waiting search with the rest', async () => {
    await searched(DEMO_SESSION)
    vi.useFakeTimers()
    fireEvent.click(screen.getByRole('button', { name: /^Filters/ }))
    fireEvent.change(screen.getByRole('combobox', { name: 'material' }), { target: { value: 'wood' } })
    await pass(100)
    emit('SIGNED_OUT', null)
    await pass(600)
    expect(searchCount()).toBe(1)
    expectCleared()
  })
})
