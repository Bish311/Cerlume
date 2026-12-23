import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, render, screen } from '@testing-library/react'
import { createBrowserRouter, RouterProvider } from 'react-router'
import { afterEach, expect, it, vi } from 'vitest'
import { APP_ROUTES } from './app-routes'

vi.mock('../lib/supabase', async () => {
  const { fakeSupabase } = await import('../test/fake-supabase')
  return { getSupabase: () => fakeSupabase(null) }
})

afterEach(() => {
  cleanup()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

it('does not restore the first page position when the skip link is used later', async () => {
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
  vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(Response.json({ items: [], total: 0 }))))
  const scrollTo = vi.fn()
  vi.stubGlobal('scrollTo', scrollTo)
  const router = createBrowserRouter(APP_ROUTES)
  render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  )
  vi.stubGlobal('scrollY', 800)
  await act(() => router.navigate('/all'))
  vi.stubGlobal('scrollY', 0)
  scrollTo.mockClear()

  await act(async () => {
    screen.getByRole('link', { name: 'Skip to content' }).click()
    await new Promise((done) => setTimeout(done, 50))
  })

  expect(router.state.location.hash).toBe('#content')
  expect(scrollTo).not.toHaveBeenCalledWith(0, 800)
})

it('keeps one first load scroll position away from another address', () => {
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
  vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(Response.json({ items: [], total: 0 }))))
  const scrollTo = vi.fn()
  vi.stubGlobal('scrollTo', scrollTo)
  sessionStorage.clear()

  function firstLoad(path: string) {
    cleanup()
    window.history.replaceState(null, '', path)
    scrollTo.mockClear()
    const router = createBrowserRouter(APP_ROUTES)
    render(
      <QueryClientProvider client={new QueryClient()}>
        <RouterProvider router={router} />
      </QueryClientProvider>,
    )
    expect(router.state.location.key).toBe('default')
  }

  firstLoad('/all')
  vi.stubGlobal('scrollY', 800)
  window.dispatchEvent(new Event('pagehide'))
  vi.stubGlobal('scrollY', 0)

  firstLoad('/d/shoes')
  expect(scrollTo).not.toHaveBeenCalledWith(0, 800)

  firstLoad('/all')
  expect(scrollTo).toHaveBeenCalledWith(0, 800)
})
