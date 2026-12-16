import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router'
import { useSession } from '../../api/auth'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { PRIVATE_UPLOAD_NOTICE } from '../../lib/private-notice'
import { ADMIN_SESSION, DEMO_SESSION } from '../../test/fake-supabase'
import { sentForm } from '../../test/request'
import { UploadPage } from './upload-page'

let session: unknown = DEMO_SESSION

vi.mock('../../lib/supabase', async () => {
  const { fakeSupabase } = await import('../../test/fake-supabase')
  return { getSupabase: () => fakeSupabase(session) }
})

const STEPS = ['validate', 'compress', 'dedupe', 'enrich', 'embed', 'upsert']

function frames(): string {
  let body = ''
  for (const step of STEPS) {
    body += `event: step\ndata: ${JSON.stringify({ step, status: 'done', detail: '' })}\n\n`
  }
  return `${body}event: done\ndata: {"product_id":"p-new"}\n\n`
}

function LoginMarker() {
  const location = useLocation()
  return <p>{`login ${location.search}`}</p>
}

function SessionProbe() {
  const { session } = useSession()
  return session ? <p>session loaded</p> : null
}

function renderPage() {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter initialEntries={['/dashboard/upload']}>
        <Routes>
          <Route path="/dashboard/upload" element={<UploadPage />} />
          <Route path="/login" element={<LoginMarker />} />
        </Routes>
        <SessionProbe />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

function fillAndSubmit() {
  fireEvent.change(screen.getByLabelText('Title'), { target: { value: 'Bish1 walnut chair' } })
  fireEvent.change(screen.getByLabelText('Price (USD)'), { target: { value: '1299' } })
  fireEvent.change(screen.getByLabelText('Stock'), { target: { value: '3' } })
  const file = new File(['x'], 'chair.jpg', { type: 'image/jpeg' })
  fireEvent.change(screen.getByLabelText('Photo'), { target: { files: [file] } })
  fireEvent.click(screen.getByRole('button', { name: 'Upload' }))
}

beforeEach(() => {
  session = DEMO_SESSION
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
})

afterEach(() => {
  cleanup()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

describe('UploadPage', () => {
  it('shows all six steps, then a link to the new product', async () => {
    const stub = vi.fn<typeof fetch>().mockResolvedValue(new Response(frames()))
    vi.stubGlobal('fetch', stub)
    renderPage()
    fillAndSubmit()
    const link = await screen.findByRole('link', { name: 'View product' })
    expect(link.getAttribute('href')).toBe('/p/p-new')
    expect(screen.getAllByText(/: done$/)).toHaveLength(6)
    const form = sentForm(stub.mock.calls[0]?.[1])
    expect(form.get('price_cents')).toBe('129900')
    expect(form.get('inventory_count')).toBe('3')
  })

  it('shows the message of a 409 duplicate', async () => {
    const body = { error: 'duplicate_image', message: 'you already uploaded this', trace_id: 't1' }
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json(body, { status: 409 })))
    renderPage()
    fillAndSubmit()
    expect((await screen.findByRole('alert')).textContent).toContain('you already uploaded this')
    expect(screen.queryByRole('link', { name: 'View product' })).toBeNull()
  })

  it('moves focus to the result when the upload finishes', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(frames())))
    renderPage()
    fillAndSubmit()
    const link = await screen.findByRole('link', { name: 'View product' })
    expect(document.activeElement).toBe(link.parentElement)
  })

  it('sends a 401 to the login page and keeps the way back', async () => {
    const body = { error: 'unauthorized', message: 'invalid or expired token', trace_id: 't3' }
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json(body, { status: 401 })))
    renderPage()
    fillAndSubmit()
    expect(await screen.findByText('login ?next=%2Fdashboard%2Fupload')).toBeTruthy()
  })

  it('says so when the server cannot be reached', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    renderPage()
    fillAndSubmit()
    expect((await screen.findByRole('alert')).textContent).toBe('Could not reach the server')
  })

  it('tells a demo user that private uploads are removed every night', async () => {
    vi.stubGlobal('fetch', vi.fn())
    renderPage()
    expect(await screen.findByText(PRIVATE_UPLOAD_NOTICE)).toBeTruthy()
  })

  it('does not show the nightly removal notice to an admin', async () => {
    session = ADMIN_SESSION
    vi.stubGlobal('fetch', vi.fn())
    renderPage()
    await screen.findByText('session loaded')
    expect(screen.queryByText(PRIVATE_UPLOAD_NOTICE)).toBeNull()
  })

  it('uses a decimal keypad for the price', () => {
    vi.stubGlobal('fetch', vi.fn())
    renderPage()
    expect(screen.getByLabelText('Price (USD)').getAttribute('inputmode')).toBe('decimal')
    expect(screen.queryByText(/brand cannot be cleared/i)).toBeNull()
  })

  it('blocks a submit without a photo', () => {
    const stub = vi.fn()
    vi.stubGlobal('fetch', stub)
    renderPage()
    fireEvent.change(screen.getByLabelText('Title'), { target: { value: 'Bish1 chair' } })
    fireEvent.change(screen.getByLabelText('Price (USD)'), { target: { value: '10' } })
    fireEvent.change(screen.getByLabelText('Stock'), { target: { value: '1' } })
    fireEvent.click(screen.getByRole('button', { name: 'Upload' }))
    expect(screen.getByRole('alert').textContent).toMatch(/photo/i)
    expect(stub).not.toHaveBeenCalled()
  })
})
