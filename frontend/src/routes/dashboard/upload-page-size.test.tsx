import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { MAX_IMAGE_BYTES } from '../../lib/image-limit'
import { DEMO_SESSION } from '../../test/fake-supabase'
import { UploadPage } from './upload-page'

vi.mock('../../lib/supabase', async () => {
  const { fakeSupabase } = await import('../../test/fake-supabase')
  return { getSupabase: () => fakeSupabase(DEMO_SESSION) }
})

function submitWithImageOfSize(size: number, type = 'image/jpeg') {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>
        <UploadPage />
      </MemoryRouter>
    </QueryClientProvider>,
  )
  fireEvent.change(screen.getByLabelText('Title'), { target: { value: 'Bish1 walnut chair' } })
  fireEvent.change(screen.getByLabelText('Price (USD)'), { target: { value: '1299' } })
  fireEvent.change(screen.getByLabelText('Stock'), { target: { value: '3' } })
  const file = new File(['x'], 'chair.jpg', { type })
  Object.defineProperty(file, 'size', { value: size })
  fireEvent.change(screen.getByLabelText('Photo'), { target: { files: [file] } })
  fireEvent.click(screen.getByRole('button', { name: 'Upload' }))
}

beforeEach(() => {
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
})

afterEach(() => {
  cleanup()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

describe('UploadPage image size', () => {
  it('blocks an image over 10 MB before sending anything', () => {
    const stub = vi.fn()
    vi.stubGlobal('fetch', stub)
    submitWithImageOfSize(MAX_IMAGE_BYTES + 1)
    expect(screen.getByRole('alert').textContent).toBe('Images must be 10 MB or smaller.')
    expect(stub).not.toHaveBeenCalled()
  })

  it('offers only JPEG, PNG and WebP in the file picker', () => {
    vi.stubGlobal('fetch', vi.fn())
    submitWithImageOfSize(MAX_IMAGE_BYTES + 1)
    expect(screen.getByLabelText('Photo').getAttribute('accept')).toBe('image/jpeg,image/png,image/webp')
  })

  it('blocks an image of another type before sending anything', () => {
    const stub = vi.fn()
    vi.stubGlobal('fetch', stub)
    submitWithImageOfSize(5, 'image/gif')
    expect(screen.getByRole('alert').textContent).toBe('Choose a JPEG, PNG or WebP photo.')
    expect(stub).not.toHaveBeenCalled()
  })

  it('blocks a file that is not an image before sending anything', () => {
    const stub = vi.fn()
    vi.stubGlobal('fetch', stub)
    submitWithImageOfSize(5, 'text/plain')
    expect(screen.getByRole('alert').textContent).toBe('Choose a JPEG, PNG or WebP photo.')
    expect(stub).not.toHaveBeenCalled()
  })

  it('allows an image of exactly 10 MB', async () => {
    const stub = vi.fn().mockResolvedValue(new Response(''))
    vi.stubGlobal('fetch', stub)
    submitWithImageOfSize(MAX_IMAGE_BYTES)
    await waitFor(() => {
      expect(stub).toHaveBeenCalledTimes(1)
    })
    expect(screen.queryByText('Images must be 10 MB or smaller.')).toBeNull()
  })
})
