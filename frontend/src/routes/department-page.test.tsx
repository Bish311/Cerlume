import { act, cleanup, fireEvent, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { lastParams, requested, stubApi } from '../test/catalogue-api'
import { renderApp } from '../test/render-app'

vi.mock('../lib/supabase', async () => {
  const { fakeSupabase } = await import('../test/fake-supabase')
  return { getSupabase: () => fakeSupabase(null) }
})

function press(name: string) {
  fireEvent.click(screen.getByRole('button', { name }))
}

beforeEach(() => {
  sessionStorage.clear()
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
  stubApi()
})

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

describe('department page', () => {
  it('shows the department name and its public products', async () => {
    renderApp('/d/shoes')
    expect(await screen.findByRole('heading', { level: 1, name: 'Shoes' })).toBeTruthy()
    expect(await screen.findByText('Bish1 shoes item at 0')).toBeTruthy()
    expect(lastParams()).toEqual({ limit: '24', offset: '0', department: 'shoes' })
  })

  it('keeps the page in the URL and returns to it on browser back', async () => {
    const router = renderApp('/d/shoes?page=2')
    await screen.findByText('Bish1 shoes item at 24')
    expect(lastParams().offset).toBe('24')
    press('Next')
    await screen.findByText('Bish1 shoes item at 48')
    expect(router.state.location.search).toBe('?page=3')
    press('Previous')
    await screen.findByText('Bish1 shoes item at 24')
    expect(router.state.location.search).toBe('?page=2')
    press('Previous')
    await screen.findByText('Bish1 shoes item at 0')
    expect(router.state.location.search).toBe('')
    await act(() => router.navigate(-1))
    await screen.findByText('Bish1 shoes item at 24')
    expect(router.state.location.search).toBe('?page=2')
  })

  it('scrolls to the top when the page changes', async () => {
    renderApp('/d/shoes')
    await screen.findByText('Bish1 shoes item at 0')
    const scrollTo = vi.spyOn(window, 'scrollTo')
    press('Next')
    await waitFor(() => {
      expect(scrollTo).toHaveBeenCalledWith(0, 0)
    })
  })

  it.each(['0', '-1', 'abc', '1.5', '1e3', ''])('treats page=%s as page 1', async (page) => {
    renderApp(`/d/shoes?page=${page}`)
    await screen.findByText('Bish1 shoes item at 0')
    expect(lastParams().offset).toBe('0')
  })

  it.each([
    ['/d/shoes?page=50', '/d/shoes'],
    ['/d/shoes?page=99999999999', '/d/shoes'],
    ['/all?page=50', '/all'],
  ])('offers the first page when %s has no products', async (path, first) => {
    renderApp(path)
    expect(await screen.findByText('No products on this page')).toBeTruthy()
    expect(screen.queryByRole('alert')).toBeNull()
    expect(screen.getByRole('link', { name: 'Go to the first page' }).getAttribute('href')).toBe(first)
  })

  it('does not reuse the products of another department', async () => {
    const router = renderApp('/d/shoes')
    await screen.findByText('Bish1 shoes item at 0')
    await act(() => router.navigate('/d/bags'))
    expect(await screen.findByText('Bish1 bags item at 0')).toBeTruthy()
    expect(screen.queryByText('Bish1 shoes item at 0')).toBeNull()
  })

  it('says an unknown department was not found and requests no products', async () => {
    renderApp('/d/unknown')
    expect(await screen.findByRole('heading', { name: 'Department not found' })).toBeTruthy()
    expect(screen.getByRole('link', { name: 'Back to home' }).getAttribute('href')).toBe('/')
    expect(requested('/api/products')).toHaveLength(0)
  })

  it('shows loading and requests no products until the departments arrive', () => {
    stubApi(() => new Promise<Response>(() => undefined))
    renderApp('/d/shoes')
    expect(screen.getByRole('status').textContent).toBe('Loading products')
    expect(requested('/api/products')).toHaveLength(0)
  })

  it('shows the error when the departments request fails', async () => {
    const body = { error: 'not_found', message: 'Departments are unavailable', trace_id: 'trace-bish2' }
    stubApi(() => Promise.resolve(Response.json(body, { status: 404 })))
    renderApp('/d/shoes')
    expect((await screen.findByRole('alert')).textContent).toContain('Departments are unavailable')
    expect(screen.queryByText('Department not found')).toBeNull()
    expect(requested('/api/products')).toHaveLength(0)
  })
})

describe('all products page', () => {
  it('shows every public product with no department', async () => {
    renderApp('/all')
    expect(screen.getByRole('heading', { level: 1, name: 'All products' })).toBeTruthy()
    await screen.findByText('Bish1 any item at 0')
    expect(lastParams()).toEqual({ limit: '24', offset: '0' })
    press('Next')
    await screen.findByText('Bish1 any item at 24')
  })

  it('is linked from the footer, and browsing never searches', async () => {
    const router = renderApp('/d/shoes')
    await screen.findByText('Bish1 shoes item at 0')
    press('Next')
    await screen.findByText('Bish1 shoes item at 24')
    fireEvent.click(screen.getByRole('link', { name: 'See all products' }))
    await screen.findByText('Bish1 any item at 0')
    expect(router.state.location.pathname).toBe('/all')
    expect(requested('/api/search')).toHaveLength(0)
  })
})
