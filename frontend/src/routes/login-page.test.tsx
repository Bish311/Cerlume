import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { LoginPage } from './login-page'

const signInWithPassword = vi.fn()

vi.mock('../lib/supabase', () => ({ getSupabase: () => ({ auth: { signInWithPassword } }) }))

function renderPage(entry: string) {
  const client = new QueryClient({ defaultOptions: { mutations: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[entry]}>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/dashboard/upload" element={<p>upload screen</p>} />
          <Route path="/dashboard" element={<p>dashboard home</p>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

function submit(email: string, password: string) {
  fireEvent.change(screen.getByLabelText('Email'), { target: { value: email } })
  fireEvent.change(screen.getByLabelText('Password'), { target: { value: password } })
  fireEvent.click(screen.getByRole('button', { name: 'Sign in' }))
}

beforeEach(() => {
  vi.stubEnv('VITE_DEMO_EMAIL', 'demo@example.com')
  vi.stubEnv('VITE_DEMO_PASSWORD', 'demo-pass-1')
})

afterEach(() => {
  cleanup()
  vi.clearAllMocks()
  vi.unstubAllEnvs()
})

describe('LoginPage', () => {
  it('shows the demo credentials', () => {
    renderPage('/login')
    expect(screen.getByText('demo@example.com')).toBeTruthy()
    expect(screen.getByText('demo-pass-1')).toBeTruthy()
  })

  it('shows the error for a wrong password and stays on the page', async () => {
    signInWithPassword.mockResolvedValue({ data: {}, error: { message: 'Invalid login credentials' } })
    renderPage('/login?next=%2Fdashboard%2Fupload')
    submit('bish1@example.com', 'wrong')
    expect((await screen.findByRole('alert')).textContent).toBe('Invalid login credentials')
    expect(screen.queryByText('upload screen')).toBeNull()
  })

  it('redirects to next after a good login', async () => {
    signInWithPassword.mockResolvedValue({ data: { session: {} }, error: null })
    renderPage('/login?next=%2Fdashboard%2Fupload')
    submit('bish1@example.com', 'right')
    expect(await screen.findByText('upload screen')).toBeTruthy()
    expect(signInWithPassword).toHaveBeenCalledWith({
      email: 'bish1@example.com',
      password: 'right',
    })
  })

  it('goes to the dashboard when next is missing or external', async () => {
    signInWithPassword.mockResolvedValue({ data: { session: {} }, error: null })
    renderPage('/login?next=https%3A%2F%2Fexample.com')
    submit('bish1@example.com', 'right')
    expect(await screen.findByText('dashboard home')).toBeTruthy()
  })
})
