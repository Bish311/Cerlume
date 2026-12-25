import { act, cleanup, fireEvent, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { TITLE, go, router, searchCount, searched, start, submit } from '../test/search-app'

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
  vi.restoreAllMocks()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

describe('scroll position and search', () => {
  it('goes to the top when a search is submitted on the results page', async () => {
    await searched(null)
    const scrollTo = vi.spyOn(window, 'scrollTo')
    submit('grey lamp')
    expect(scrollTo).toHaveBeenCalledWith(0, 0)
    await screen.findByText(TITLE)
  })

  it('does not move the page when a filter changes', async () => {
    await searched(null)
    const scrollTo = vi.spyOn(window, 'scrollTo')
    fireEvent.click(screen.getByRole('button', { name: /^Filters/ }))
    fireEvent.change(screen.getByRole('combobox', { name: 'material' }), { target: { value: 'wood' } })
    await waitFor(() => {
      expect(searchCount()).toBe(2)
    })
    await screen.findByText(TITLE)
    expect(scrollTo).not.toHaveBeenCalled()
  })

  it('keeps the position of the page it left, for Back', async () => {
    start(null)
    await go('/chat')
    const scrollTo = vi.spyOn(window, 'scrollTo').mockImplementation((_, y) => {
      vi.stubGlobal('scrollY', y)
    })
    vi.stubGlobal('scrollY', 800)
    submit('grey sofa')
    await screen.findByText(TITLE)
    expect(scrollTo).toHaveBeenLastCalledWith(0, 0)
    await act(() => router.navigate(-1))
    expect(scrollTo).toHaveBeenLastCalledWith(0, 800)
  })
})
