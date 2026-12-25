import { act, cleanup, fireEvent, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { VOCAB_FIELDS } from '../lib/vocab'
import { FOUND, SIGN_IN_REQUIRED, TITLE, follow, inTurn, reply, searchCount, start, submit } from '../test/search-app'

vi.mock('../lib/supabase', async () => {
  const { liveSupabase } = await import('../test/fake-supabase')
  return { getSupabase: () => liveSupabase.current, sendCode: vi.fn(), verifyCode: vi.fn() }
})

beforeEach(() => {
  sessionStorage.clear()
  vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000')
})

afterEach(() => {
  cleanup()
  vi.useRealTimers()
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

async function results(...later: (() => Promise<Response>)[]) {
  start(null, inTurn(reply(FOUND), ...later))
  submit('grey sofa')
  await screen.findByText(TITLE)
}

function expectNoFilterControls() {
  expect(screen.queryByRole('button', { name: /^Filters/ })).toBeNull()
  expect(screen.queryByRole('button', { name: /^Remove filter/ })).toBeNull()
  for (const field of VOCAB_FIELDS) {
    expect(screen.queryByRole('combobox', { name: field })).toBeNull()
  }
}

describe('search results after a search rejected for sign-in', () => {
  it('offers none, before or after the prompt is closed', async () => {
    start(null, reply(SIGN_IN_REQUIRED, 401))
    submit('grey sofa')
    await screen.findByRole('dialog')
    expectNoFilterControls()
    fireEvent.click(screen.getByRole('button', { name: 'Not now' }))
    expectNoFilterControls()
    expect(searchCount()).toBe(1)
  })

  it('takes the filters away when a filter change is rejected for sign-in', async () => {
    await results(reply(SIGN_IN_REQUIRED, 401))
    fireEvent.click(screen.getByRole('button', { name: 'Remove filter grey' }))
    await screen.findByRole('dialog')
    expectNoFilterControls()
    fireEvent.click(screen.getByRole('button', { name: 'Not now' }))
    expectNoFilterControls()
    expect(document.activeElement).toBe(screen.getByRole('group', { name: 'Search filters' }))
    expect(searchCount()).toBe(2)
  })

  async function rejectedSelectChange() {
    await results(reply(SIGN_IN_REQUIRED, 401))
    fireEvent.click(screen.getByRole('button', { name: /^Filters/ }))
    const material = screen.getByRole('combobox', { name: 'material' })
    material.focus()
    fireEvent.change(material, { target: { value: 'wood' } })
    await screen.findByRole('dialog')
  }

  it('drops a waiting filter change when an earlier search is rejected', async () => {
    let reject: (response: Response) => void = () => undefined
    const late = new Promise<Response>((done) => (reject = done))
    start(null, inTurn(reply(FOUND), () => late, reply(SIGN_IN_REQUIRED, 401)))
    submit('grey sofa')
    await screen.findByText(TITLE)
    vi.useFakeTimers()
    fireEvent.click(screen.getByRole('button', { name: /^Filters/ }))
    fireEvent.change(screen.getByRole('combobox', { name: 'material' }), { target: { value: 'wood' } })
    await act(() => vi.advanceTimersByTimeAsync(500))
    fireEvent.change(screen.getByRole('combobox', { name: 'colour' }), { target: { value: 'black' } })
    reject(Response.json(SIGN_IN_REQUIRED, { status: 401 }))
    await act(() => vi.advanceTimersByTimeAsync(10))
    const prompt = screen.getByRole('dialog')
    await act(() => vi.advanceTimersByTimeAsync(2000))
    expect(searchCount()).toBe(2)
    expect(screen.getByRole('dialog')).toBe(prompt)
  })

  it.each([
    ['Not now', () => fireEvent.click(screen.getByRole('button', { name: 'Not now' }))],
    ['Escape', () => fireEvent.keyDown(document, { key: 'Escape' })],
  ])('moves focus to the content when the panel is gone and the prompt is closed by %s', async (_, close) => {
    await rejectedSelectChange()
    close()
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(document.activeElement).toBe(document.getElementById('content'))
  })

  it('gives focus to the content of the sign-in page when the prompt is followed', async () => {
    await rejectedSelectChange()
    follow('Sign in')
    expect(screen.getByRole('heading', { name: 'Sign in' })).toBeTruthy()
    expect(document.activeElement).toBe(document.getElementById('content'))
  })
})
