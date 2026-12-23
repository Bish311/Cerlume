import { cleanup, fireEvent, screen } from '@testing-library/react'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { stubApi } from '../test/catalogue-api'
import { renderApp } from '../test/render-app'

vi.mock('../lib/supabase', async () => {
  const { fakeSupabase } = await import('../test/fake-supabase')
  return { getSupabase: () => fakeSupabase(null) }
})

const cardRendered = vi.hoisted(() => vi.fn())

vi.mock('./product-card', () => ({
  ProductCard: () => {
    cardRendered()
    return <p>Bish1 card</p>
  },
}))

beforeEach(() => {
  sessionStorage.clear()
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
  stubApi()
})

afterEach(() => {
  cleanup()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

it('does not render the home cards again while a search is typed', async () => {
  renderApp('/')
  await screen.findAllByText('Bish1 card')
  const before = cardRendered.mock.calls.length
  const field = screen.getByLabelText<HTMLInputElement>('Search products')
  for (const text of ['g', 'gr', 'gre', 'grey']) {
    fireEvent.change(field, { target: { value: text } })
  }
  expect(field.value).toBe('grey')
  expect(cardRendered.mock.calls.length).toBe(before)
})
