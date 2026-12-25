import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { LoginPage } from './login-page'

vi.mock('@supabase/supabase-js', () => ({
  createClient: () => ({ auth: { signInWithOtp: () => Promise.resolve({ data: {}, error: null }) } }),
}))

function renderPage() {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter initialEntries={['/login']}>
        <LoginPage />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

beforeEach(() => {
  vi.stubEnv('VITE_SUPABASE_URL', 'http://localhost:54321')
  vi.stubEnv('VITE_SUPABASE_ANON_KEY', 'anon-key')
})

afterEach(() => {
  cleanup()
  vi.unstubAllEnvs()
})

describe('LoginPage focus', () => {
  it('takes no focus on the first load', () => {
    renderPage()
    expect(document.activeElement).toBe(document.body)
  })

  it('moves focus to the code field once the code is sent, and back to the email field', async () => {
    renderPage()
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'bish1@example.com' } })
    fireEvent.click(screen.getByRole('button', { name: 'Email me a code' }))
    const field = await screen.findByLabelText('6-digit code')
    expect(document.activeElement).toBe(field)
    fireEvent.click(screen.getByRole('button', { name: 'Use a different email' }))
    expect(document.activeElement).toBe(screen.getByLabelText('Email'))
  })
})
