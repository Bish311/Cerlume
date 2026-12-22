import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import envTypes from '../env.d.ts?raw'
import { LoginPage } from './login-page'

const signInWithOtp = vi.fn()
const verifyOtp = vi.fn()

vi.mock('@supabase/supabase-js', () => ({
  createClient: () => ({ auth: { signInWithOtp, verifyOtp } }),
}))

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

async function askForCode(email: string) {
  fireEvent.change(screen.getByLabelText('Email'), { target: { value: email } })
  fireEvent.click(screen.getByRole('button', { name: 'Email me a code' }))
  return screen.findByLabelText('6-digit code')
}

function enterCode(code: string) {
  fireEvent.change(screen.getByLabelText('6-digit code'), { target: { value: code } })
  fireEvent.click(screen.getByRole('button', { name: 'Sign in' }))
}

beforeEach(() => {
  vi.stubEnv('VITE_SUPABASE_URL', 'http://localhost:54321')
  vi.stubEnv('VITE_SUPABASE_ANON_KEY', 'anon-key')
  signInWithOtp.mockResolvedValue({ data: {}, error: null })
})

afterEach(() => {
  cleanup()
  vi.clearAllMocks()
  vi.unstubAllEnvs()
})

describe('LoginPage', () => {
  it('asks only for an email, with no password field', () => {
    renderPage('/login')
    expect(screen.getByLabelText('Email')).toBeTruthy()
    expect(screen.queryByLabelText('Password')).toBeNull()
    expect(screen.queryByText(/demo/i)).toBeNull()
  })

  it('explains code sign-in on the email step only', async () => {
    renderPage('/login')
    const line = 'We email you a 6-digit code. No password needed.'
    expect(screen.getByText(line)).toBeTruthy()
    await askForCode('bish1@example.com')
    expect(screen.queryByText(line)).toBeNull()
  })

  it('enlarges the code field and leaves the email field as it was', async () => {
    renderPage('/login')
    expect(screen.getByLabelText('Email').classList.contains('text-2xl')).toBe(false)
    const field = await askForCode('bish1@example.com')
    expect(field.classList.contains('text-2xl')).toBe(true)
    expect(field.classList.contains('tracking-widest')).toBe(true)
    expect(field.classList.contains('min-h-11')).toBe(true)
  })

  it('sends a code that creates the user, then asks for a 6-digit code', async () => {
    renderPage('/login')
    const field = await askForCode('bish1@example.com')
    expect(signInWithOtp).toHaveBeenCalledWith({
      email: 'bish1@example.com',
      options: { shouldCreateUser: true },
    })
    expect(field.getAttribute('inputmode')).toBe('numeric')
    expect(field.getAttribute('autocomplete')).toBe('one-time-code')
    expect(field.getAttribute('maxlength')).toBe('6')
  })

  it('shows the error when the code cannot be sent and stays on the email step', async () => {
    signInWithOtp.mockResolvedValue({ data: {}, error: { message: 'Email rate limit exceeded' } })
    renderPage('/login')
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'bish1@example.com' } })
    fireEvent.click(screen.getByRole('button', { name: 'Email me a code' }))
    expect((await screen.findByRole('alert')).textContent).toBe('Email rate limit exceeded')
    expect(screen.queryByLabelText('6-digit code')).toBeNull()
  })

  it('shows a plain message for a wrong or expired code and stays on the page', async () => {
    verifyOtp.mockResolvedValue({
      data: {},
      error: { message: 'Token has expired or is invalid', code: 'otp_expired', status: 403 },
    })
    renderPage('/login?next=%2Fdashboard%2Fupload')
    await askForCode('bish1@example.com')
    enterCode('123456')
    expect((await screen.findByRole('alert')).textContent).toBe('That code is wrong or expired.')
    expect(screen.queryByText('upload screen')).toBeNull()
  })

  it('shows other verify failures as they are instead of calling the code wrong', async () => {
    verifyOtp.mockResolvedValue({ data: {}, error: { message: 'Email rate limit exceeded', code: 'over_request_rate_limit', status: 429 } })
    renderPage('/login')
    await askForCode('bish1@example.com')
    enterCode('123456')
    expect((await screen.findByRole('alert')).textContent).toBe('Email rate limit exceeded')
  })

  it('verifies the code as an email code and redirects to next', async () => {
    verifyOtp.mockResolvedValue({ data: { session: {} }, error: null })
    renderPage('/login?next=%2Fdashboard%2Fupload')
    await askForCode('bish1@example.com')
    enterCode('123456')
    expect(await screen.findByText('upload screen')).toBeTruthy()
    expect(verifyOtp).toHaveBeenCalledWith({
      email: 'bish1@example.com',
      token: '123456',
      type: 'email',
    })
  })

  it('goes to the dashboard when next is missing or external', async () => {
    verifyOtp.mockResolvedValue({ data: { session: {} }, error: null })
    renderPage('/login?next=https%3A%2F%2Fexample.com')
    await askForCode('bish1@example.com')
    enterCode('123456')
    expect(await screen.findByText('dashboard home')).toBeTruthy()
  })

  it('no longer declares shared demo credentials', () => {
    expect(envTypes).not.toContain('VITE_DEMO')
  })
})
