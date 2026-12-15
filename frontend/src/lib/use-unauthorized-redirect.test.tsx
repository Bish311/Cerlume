import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api/client'
import { useUnauthorizedRedirect } from './use-unauthorized-redirect'

const signOut = vi.hoisted(() => vi.fn())

vi.mock('./supabase', () => ({ getSupabase: () => ({ auth: { signOut } }) }))

function Trigger({ error }: { error: Error }) {
  const redirect = useUnauthorizedRedirect()
  return (
    <button
      type="button"
      onClick={() => {
        redirect(error)
      }}
    >
      go
    </button>
  )
}

function Login() {
  const location = useLocation()
  return <p>{`login ${location.search}`}</p>
}

function renderTrigger(error: Error) {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter initialEntries={['/dashboard/upload']}>
        <Routes>
          <Route path="/dashboard/upload" element={<Trigger error={error} />} />
          <Route path="/login" element={<Login />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
  fireEvent.click(screen.getByRole('button', { name: 'go' }))
}

const UNAUTHORIZED = new ApiError(401, 'unauthorized', 'invalid or expired token', 't1')

beforeEach(() => {
  signOut.mockReset()
})

afterEach(cleanup)

describe('useUnauthorizedRedirect', () => {
  it('signs out first, then redirects to login with the way back', async () => {
    let finish: () => void = () => undefined
    signOut.mockReturnValue(
      new Promise((resolve) => {
        finish = () => {
          resolve({ error: null })
        }
      }),
    )
    renderTrigger(UNAUTHORIZED)
    await vi.waitFor(() => {
      expect(signOut).toHaveBeenCalledTimes(1)
    })
    expect(screen.queryByText(/^login/)).toBeNull()
    finish()
    expect(await screen.findByText('login ?next=%2Fdashboard%2Fupload')).toBeTruthy()
  })

  it('still redirects when sign out fails', async () => {
    signOut.mockResolvedValue({ error: new Error('offline') })
    renderTrigger(UNAUTHORIZED)
    expect(await screen.findByText('login ?next=%2Fdashboard%2Fupload')).toBeTruthy()
  })

  it('ignores errors that are not a 401', () => {
    renderTrigger(new ApiError(500, 'internal_error', 'boom', 't2'))
    expect(signOut).not.toHaveBeenCalled()
    expect(screen.getByRole('button', { name: 'go' })).toBeTruthy()
  })
})
