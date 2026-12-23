import { act, cleanup, fireEvent, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { stubApi } from '../test/catalogue-api'
import { TITLE, follow, go, router, searchBox, start, submit } from '../test/search-app'

vi.mock('../lib/supabase', async () => {
  const { liveSupabase } = await import('../test/fake-supabase')
  return { getSupabase: () => liveSupabase.current, sendCode: vi.fn(), verifyCode: vi.fn() }
})

vi.mock('./login-page', () => ({
  LoginPage: () => <input aria-label="Own field" autoFocus />,
}))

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

function content() {
  return screen.getByRole('main')
}

async function blurThenGo(path: string) {
  act(() => {
    ;(document.activeElement as HTMLElement | null)?.blur()
  })
  await go(path)
}

describe('focus on a route change', () => {
  it('leaves focus alone on the first load', () => {
    start(null)
    expect(document.activeElement).toBe(document.body)
  })

  it('moves to the content, without scrolling, when the path changes', async () => {
    start(null)
    const focus = vi.spyOn(content(), 'focus')
    await go('/all')
    expect(document.activeElement).toBe(content())
    expect(focus).toHaveBeenCalledWith({ preventScroll: true })
    expect(content().classList).toContain('focus-visible:outline-none')
  })

  it('moves when the page number changes, not for a hash or another parameter', async () => {
    start(null)
    await go('/all')
    await blurThenGo('/all?page=2')
    expect(document.activeElement).toBe(content())
    await blurThenGo('/all?page=2&ref=bish1')
    expect(document.activeElement).toBe(document.body)
    await blurThenGo('/all?page=2#content')
    expect(document.activeElement).toBe(document.body)
  })

  it('moves after a footer link is followed', async () => {
    start(null)
    const link = screen.getByRole('link', { name: 'See all products' })
    link.focus()
    fireEvent.click(link)
    await screen.findByRole('heading', { name: 'All products' })
    expect(document.activeElement).toBe(content())
  })

  it('moves to the content on every pager step, cached pages too', async () => {
    start(null)
    stubApi()
    await go('/all')
    const press = async (name: string, offset: number) => {
      const button = await screen.findByRole('button', { name })
      button.focus()
      fireEvent.click(button)
      await screen.findByText(`Bish1 any item at ${String(offset)}`)
      expect(document.activeElement).toBe(content())
    }
    await press('Next', 24)
    await press('Previous', 0)
    await press('Next', 24)
  })

  it('leaves focus where the new page put it', async () => {
    start(null)
    await go('/login')
    expect(document.activeElement).toBe(screen.getByLabelText('Own field'))
  })

  it('keeps focus in the search field when the header search changes the page', async () => {
    start(null)
    await go('/chat')
    searchBox().focus()
    submit('grey sofa')
    await screen.findByText(TITLE)
    expect(router.state.location.pathname).toBe('/')
    expect(document.activeElement).toBe(searchBox())
  })

  it('moves to the content on Back to a page reached by the header search', async () => {
    start(null)
    await go('/chat')
    submit('grey sofa')
    await screen.findByText(TITLE)
    follow('Chat')
    await screen.findByRole('heading', { name: 'Ask about the catalogue' })
    searchBox().focus()
    await act(() => router.navigate(-1))
    expect(router.state.location.pathname).toBe('/')
    expect(document.activeElement).toBe(content())
  })
})
