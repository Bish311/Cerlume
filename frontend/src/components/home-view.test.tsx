import { cleanup, fireEvent, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { requested, stubApi } from '../test/catalogue-api'
import { makeProduct } from '../test/product-fixture'
import { renderApp } from '../test/render-app'
import { FOUND, TITLE } from '../test/search-app'

vi.mock('../lib/supabase', async () => {
  const { fakeSupabase } = await import('../test/fake-supabase')
  return { getSupabase: () => fakeSupabase(null) }
})

function shelf(slug: string, name: string) {
  const image = `http://localhost:8000/images/${slug}`
  return {
    slug,
    name,
    cover: makeProduct({ id: `${slug}-cover`, image_url: `${image}-cover.jpg`, card_image_url: `${image}-cover-card.jpg` }),
    items: [
      makeProduct({ id: `${slug}-1`, title: `Bish1 ${name} one`, image_url: `${image}-1.jpg` }),
      makeProduct({ id: `${slug}-2`, title: `Bish1 ${name} two`, image_url: `${image}-2.jpg` }),
    ],
  }
}

const SHELVES = [shelf('shoes', 'Shoes'), shelf('bags', 'Bags')]

function answer(departments: unknown[], status = 200) {
  stubApi(() => Promise.resolve(Response.json({ departments }, { status })))
}

async function open() {
  renderApp('/')
  return within(await screen.findByRole('navigation', { name: 'Departments' }))
}

beforeEach(() => {
  sessionStorage.clear()
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
  answer(SHELVES)
})

afterEach(() => {
  cleanup()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

describe('home page', () => {
  it('links each department from a tile showing its cover photo', async () => {
    const tiles = await open()
    const links = tiles.getAllByRole('link')
    expect(links.map((link) => [link.textContent, link.getAttribute('href')])).toEqual([
      ['Shoes', '/d/shoes'],
      ['Bags', '/d/bags'],
    ])
    const photo = links[0]?.querySelector('img')
    expect(photo?.getAttribute('alt')).toBe('')
    expect(photo?.getAttribute('src')).toBe('http://localhost:8000/images/shoes-cover-card.jpg')
    expect(photo?.getAttribute('loading')).toBe('eager')
  })

  it('shows one shelf per department with its products and a see all link', async () => {
    await open()
    const shoes = within(screen.getByRole('region', { name: 'Shoes' }))
    expect(shoes.getByRole('heading', { level: 2, name: 'Shoes' })).toBeTruthy()
    expect(shoes.getAllByRole('listitem')).toHaveLength(2)
    expect(shoes.getByRole('img', { name: 'Bish1 Shoes one' }).getAttribute('loading')).toBe('lazy')
    expect(shoes.getByRole('img', { name: 'Bish1 Shoes two' })).toBeTruthy()
    expect(shoes.getByRole('link', { name: 'See all Shoes' }).getAttribute('href')).toBe('/d/shoes')
    expect(screen.getByRole('region', { name: 'Bags' })).toBeTruthy()
  })

  it.each([
    ['keyboard', true, 1],
    ['mouse', false, 0],
  ])('scrolls a shelf card into view for %s focus: %s', async (_, visible, calls) => {
    const scrolled = vi.fn()
    await open()
    const shoes = within(screen.getByRole('region', { name: 'Shoes' }))
    const link = shoes.getByRole('link', { name: /Bish1 Shoes two/ })
    const card = link.closest('li')
    if (card) card.scrollIntoView = scrolled
    vi.spyOn(link, 'matches').mockReturnValue(visible)
    link.focus()
    expect(scrolled).toHaveBeenCalledTimes(calls)
  })

  it('sends one departments request and no search or product request', async () => {
    await open()
    expect(requested('/api/departments')).toHaveLength(1)
    expect(requested('/api/search')).toHaveLength(0)
    expect(requested('/api/products')).toHaveLength(0)
  })

  it('has one hidden page heading', async () => {
    await open()
    const headings = screen.getAllByRole('heading', { level: 1 })
    expect(headings).toHaveLength(1)
    expect(headings[0]?.textContent).toBe('Browse Cerlume')
    expect(headings[0]?.className).toBe('sr-only')
  })

  it('gives way to the search results and their filters', async () => {
    const catalogue = fetch
    vi.stubGlobal(
      'fetch',
      vi.fn((input: string) => (input.endsWith('/api/search') ? Promise.resolve(Response.json(FOUND)) : catalogue(input))),
    )
    await open()
    expect(screen.queryByRole('combobox', { name: 'colour' })).toBeNull()
    fireEvent.change(screen.getByLabelText('Search products'), { target: { value: 'grey sofa' } })
    fireEvent.click(screen.getByRole('button', { name: 'Search' }))
    expect(await screen.findByText(TITLE)).toBeTruthy()
    expect(screen.queryByRole('navigation', { name: 'Departments' })).toBeNull()
    expect(screen.queryByRole('region', { name: 'Shoes' })).toBeNull()
    expect(screen.queryByRole('heading', { name: 'Browse Cerlume' })).toBeNull()
    fireEvent.click(screen.getByRole('button', { name: /^Filters/ }))
    expect(screen.getByRole('combobox', { name: 'colour' })).toBeTruthy()
    fireEvent.click(screen.getByRole('link', { name: 'Cerlume' }))
    expect(await screen.findByRole('navigation', { name: 'Departments' })).toBeTruthy()
    expect(screen.queryByText(TITLE)).toBeNull()
  })

  it('shows placeholders until the departments arrive', () => {
    stubApi(() => new Promise<Response>(() => undefined))
    renderApp('/')
    expect(screen.getByRole('status').textContent).toBe('Loading products')
  })

  it('says so when there are no products', async () => {
    answer([])
    renderApp('/')
    expect(await screen.findByText('No products yet')).toBeTruthy()
    expect(screen.queryByRole('navigation', { name: 'Departments' })).toBeNull()
  })

  it('shows an error when the departments cannot be read', async () => {
    answer([], 404)
    renderApp('/')
    expect(await screen.findByRole('alert')).toBeTruthy()
  })
})
